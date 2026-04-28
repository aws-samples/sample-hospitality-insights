"""
TripAdvisor scraper Lambda function using TripAdvisor API.
Scrapes reviews for hotels/restaurants/attractions and stores in DynamoDB.
Uses API key from Secrets Manager for authentication.
"""
import json
import os
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, UTC
from typing import Dict, Any, List, Optional
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource('dynamodb')
secretsmanager = boto3.client('secretsmanager')

_project = os.environ.get('PROJECT_NAME', 'hospitality-insights')
_env = os.environ.get('ENVIRONMENT', 'prod')
raw_posts_table = dynamodb.Table(
    os.environ.get('RAW_POSTS_TABLE', f'{_project}-raw-posts-{_env}')
)
sources_table = dynamodb.Table(
    os.environ.get('SOURCES_TABLE', f'{_project}-sources-{_env}')
)

_api_key_cache = None
_fallback_credential_id = None
REVIEW_SCRAPE_MAX_AGE_DAYS = int(os.environ.get('REVIEW_SCRAPE_MAX_AGE_DAYS', '30'))


def get_fallback_credential_id() -> Optional[str]:
    """Find any TripAdvisor credential in Secrets Manager to use as fallback."""
    global _fallback_credential_id
    if _fallback_credential_id:
        return _fallback_credential_id
    try:
        project_name = os.environ.get('PROJECT_NAME', 'hospitality-insights')
        environment = os.environ.get('ENVIRONMENT', 'prod')
        prefix = f"{project_name}/{environment}/tripadvisor"
        response = secretsmanager.list_secrets(
            Filters=[{'Key': 'name', 'Values': [prefix]}],
            MaxResults=1
        )
        secrets = response.get('SecretList', [])
        if secrets:
            _fallback_credential_id = secrets[0]['Name']
            print(f"Found fallback TripAdvisor credential: {_fallback_credential_id}")
            return _fallback_credential_id
    except Exception as e:
        print(f"Error finding fallback credential: {str(e)}")
    return None


def get_tripadvisor_api_key(credential_id: str) -> Optional[str]:
    """Get TripAdvisor API key from Secrets Manager with caching."""
    global _api_key_cache
    if _api_key_cache:
        return _api_key_cache
    try:
        response = secretsmanager.get_secret_value(SecretId=credential_id)
        secret_string = response['SecretString']
        try:
            secret_data = json.loads(secret_string)
            _api_key_cache = secret_data.get('apiKey', secret_string)
        except json.JSONDecodeError:
            _api_key_cache = secret_string
        return _api_key_cache
    except Exception as e:
        print(f"Error retrieving API key from Secrets Manager: {str(e)}")
        return None


def current_timestamp_ms():
    return int(datetime.now(UTC).timestamp() * 1000)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    try:
        now_ms = current_timestamp_ms()
        sources = event.get('sources', [])
        tripadvisor_sources = [s for s in sources if s.get('platform') == 'tripadvisor']

        if not tripadvisor_sources:
            return {
                'statusCode': 200,
                'body': json.dumps({'message': 'No TripAdvisor sources to process', 'postsStored': 0})
            }

        total_stored = 0

        for source_config in tripadvisor_sources:
            source_id = source_config.get('sourceId')
            api_endpoint = source_config.get('apiEndpoint', '')
            location_id = source_config.get('locationId', '')
            credential_id = source_config.get('credentialId')

            print(f"DEBUG: Source config: {json.dumps(source_config)}")
            print(f"DEBUG: sourceId={source_id}, apiEndpoint={api_endpoint}, locationId={location_id}, credentialId={credential_id}")

            if not source_id or not api_endpoint or not location_id:
                print(f"Skipping source - missing sourceId={bool(source_id)}, apiEndpoint={bool(api_endpoint)}, locationId={bool(location_id)}")
                continue

            if not credential_id:
                credential_id = get_fallback_credential_id()
                if not credential_id:
                    print(f"Skipping source {source_id} - no TripAdvisor credential available")
                    continue
                print(f"Using fallback credential for source {source_id}")

            # Support both {location_id} and {locationId} placeholder formats
            reviews_url = api_endpoint.replace('{location_id}', location_id).replace('{locationId}', location_id)
            print(f"Processing TripAdvisor source {source_id}, URL: {reviews_url}")

            api_key = get_tripadvisor_api_key(credential_id)
            if not api_key:
                print(f"ERROR: Failed to get API key for source {source_id}")
                continue

            reviews = scrape_tripadvisor_reviews(reviews_url, api_key)
            print(f"  Retrieved {len(reviews)} reviews")

            for review in reviews:
                review_id = str(review.get('id', str(uuid.uuid4())))
                review_timestamp_ms = parse_tripadvisor_timestamp(review.get('published_date', ''))

                review_item = {
                    'platformSourceId': f"tripadvisor#{source_id}",
                    'timestampPostId': f"{review_timestamp_ms}#tripadvisor_{review_id}",
                    'postId': f"tripadvisor_{review_id}",
                    'sourceId': source_id,
                    'platform': 'tripadvisor',
                    'author': review.get('user', {}).get('username', 'anonymous'),
                    'content': review.get('text', ''),
                    'timestamp': review_timestamp_ms,
                    'url': review.get('url', f"https://www.tripadvisor.com/ShowUserReviews-{location_id}"),
                    'metadata': {
                        'location_id': location_id,
                        'rating': review.get('rating', 0),
                        'title': review.get('title', ''),
                        'helpful_votes': review.get('helpful_votes', 0),
                        'tripadvisor_id': review_id,
                        'trip_type': review.get('trip_type', ''),
                        'travel_date': review.get('travel_date', '')
                    },
                    'status': 'pending_analysis',
                    'createdAt': now_ms
                }

                try:
                    raw_posts_table.put_item(
                        Item=review_item,
                        ConditionExpression='attribute_not_exists(platformSourceId) AND attribute_not_exists(timestampPostId)'
                    )
                    total_stored += 1
                    print(f"      ✓ Stored review {review_id}")
                except ClientError as e:
                    if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
                        print(f"      ⊘ Review {review_id} already exists (skipped)")
                    else:
                        print(f"      ✗ DynamoDB write error for review {review_id}: {str(e)}")

        # Update lastScrapedAt for all processed sources
        for source_config in tripadvisor_sources:
            update_last_scraped(source_config.get('sourceId'))

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Successfully scraped {total_stored} reviews from {len(tripadvisor_sources)} TripAdvisor sources',
                'sourcesProcessed': len(tripadvisor_sources),
                'recordsStored': total_stored
            })
        }

    except Exception as e:
        print(f"Lambda error: {str(e)}")
        import traceback
        traceback.print_exc()
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def update_last_scraped(source_id: str) -> None:
    """Update lastScrapedAt timestamp on the source record if it exists."""
    if not source_id:
        return
    try:
        sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET lastScrapedAt = :ts',
            ExpressionAttributeValues={':ts': current_timestamp_ms()},
            ConditionExpression='attribute_exists(sourceId)'
        )
    except ClientError as e:
        if e.response['Error']['Code'] == 'ConditionalCheckFailedException':
            pass  # Source not in table (adhoc), skip silently
        else:
            print(f"Failed to update lastScrapedAt for {source_id}: {str(e)}")


def parse_tripadvisor_timestamp(timestamp_str: str) -> int:
    """Parse TripAdvisor timestamp to milliseconds."""
    try:
        if 'T' in timestamp_str:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            return int(dt.timestamp() * 1000)
        dt = datetime.strptime(timestamp_str, '%Y-%m-%d')
        return int(dt.timestamp() * 1000)
    except Exception as e:
        print(f"Error parsing timestamp '{timestamp_str}': {str(e)}")
        return current_timestamp_ms()


def scrape_tripadvisor_reviews(base_url: str, api_key: str) -> List[Dict[str, Any]]:
    try:
        params = {'key': api_key, 'language': 'en', 'limit': 10}
        url = f"{base_url}?{urllib.parse.urlencode(params)}"
        print(f"    Making API request to: {url}")
        headers = {'Accept': 'application/json'}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            response_body = response.read().decode()
            print(f"    API Response status: {response.status}")
            print(f"    API Response body (first 500 chars): {response_body[:500]}")
            data = json.loads(response_body)

        reviews = []
        for review in data.get('data', []):
            reviews.append({
                'id': review.get('id'),
                'text': review.get('text', ''),
                'title': review.get('title', ''),
                'rating': review.get('rating', 0),
                'published_date': review.get('published_date', ''),
                'travel_date': review.get('travel_date', ''),
                'user': {'username': review.get('user', {}).get('username', 'anonymous')},
                'helpful_votes': review.get('helpful_votes', 0),
                'trip_type': review.get('trip_type', ''),
                'url': review.get('url', '')
            })

        print(f"    Successfully parsed {len(reviews)} reviews")
        return reviews

    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else ''
        print(f"    ERROR: TripAdvisor API HTTP error {e.code}: {error_body}")
        return []
    except Exception as e:
        print(f"    ERROR: Exception scraping TripAdvisor: {str(e)}")
        import traceback
        traceback.print_exc()
        return []
