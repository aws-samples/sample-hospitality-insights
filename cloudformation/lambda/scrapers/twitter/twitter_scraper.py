"""
Twitter/X scraper Lambda function using Twitter API v2.
Scrapes tweets and replies, stores in DynamoDB.
Uses bearer token from Secrets Manager for authentication.
"""
import json
import os
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, UTC, timedelta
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

# Cache for bearer token
_bearer_token_cache = None

# Only scrape replies for tweets newer than this many days
REPLY_SCRAPE_MAX_AGE_DAYS = int(os.environ.get('REPLY_SCRAPE_MAX_AGE_DAYS', '7'))


def get_twitter_bearer_token(credential_id: str) -> Optional[str]:
    """Get Twitter bearer token from Secrets Manager with caching."""
    global _bearer_token_cache
    
    if _bearer_token_cache:
        return _bearer_token_cache
    
    try:
        response = secretsmanager.get_secret_value(SecretId=credential_id)
        _bearer_token_cache = response['SecretString']
        return _bearer_token_cache
    except Exception as e:
        print(f"Error retrieving bearer token from Secrets Manager: {str(e)}")
        return None


def current_timestamp_ms():
    return int(datetime.now(UTC).timestamp() * 1000)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Scrape Twitter posts for all enabled Twitter sources.
    
    Event structure from Step Functions:
    {
        "sources": [
            {
                "sourceId": "uuid",
                "platform": "twitter",
                "query": "search query or @username",
                "credentialId": "uuid"
            }
        ]
    }
    """
    try:
        now_ms = current_timestamp_ms()
        sources = event.get('sources', [])
        twitter_sources = [s for s in sources if s.get('platform') == 'twitter']

        if not twitter_sources:
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'No Twitter sources to process',
                    'postsStored': 0
                })
            }

        total_stored = 0

        for source_config in twitter_sources:
            source_id = source_config.get('sourceId')
            hashtag = source_config.get('hashtag', '')
            credential_id = source_config.get('credentialId')

            if not source_id or not hashtag:
                print(f"Skipping source - missing sourceId or hashtag")
                continue

            if not credential_id:
                print(f"Skipping source {source_id} - missing credentialId")
                continue

            print(f"Processing Twitter source {source_id}: #{hashtag}")

            # Get bearer token
            bearer_token = get_twitter_bearer_token(credential_id)
            if not bearer_token:
                print(f"Failed to get bearer token for source {source_id}")
                continue

            tweets = scrape_twitter_posts(hashtag, bearer_token)

            for tweet in tweets:
                twitter_tweet_id = str(tweet.get('id', str(uuid.uuid4())))
                tweet_timestamp_ms = parse_twitter_timestamp(tweet.get('created_at', ''))

                tweet_item = {
                    'platformSourceId': f"twitter#{source_id}",
                    'timestampPostId': f"{tweet_timestamp_ms}#twitter_{twitter_tweet_id}",
                    'postId': f"twitter_{twitter_tweet_id}",
                    'sourceId': source_id,
                    'platform': 'twitter',
                    'author': tweet.get('author_username', 'unknown'),
                    'content': tweet.get('text', ''),
                    'timestamp': tweet_timestamp_ms,
                    'url': f"https://twitter.com/{tweet.get('author_username', 'i')}/status/{twitter_tweet_id}",
                    'metadata': {
                        'likes': tweet.get('public_metrics', {}).get('like_count', 0),
                        'retweets': tweet.get('public_metrics', {}).get('retweet_count', 0),
                        'replies': tweet.get('public_metrics', {}).get('reply_count', 0),
                        'twitter_id': twitter_tweet_id,
                        'latest_reply_ts': 0
                    },
                    'status': 'pending_analysis',
                    'createdAt': now_ms
                }

                try:
                    raw_posts_table.put_item(
                        Item=tweet_item,
                        ConditionExpression='attribute_not_exists(platformSourceId) AND attribute_not_exists(timestampPostId)'
                    )
                    total_stored += 1
                except ClientError as e:
                    if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
                        print(f"DynamoDB write error: {str(e)}")
                    else:
                        # Tweet already exists: fetch its latest_reply_ts
                        existing_tweet = raw_posts_table.get_item(
                            Key={
                                'platformSourceId': f"twitter#{source_id}",
                                'timestampPostId': f"{tweet_timestamp_ms}#twitter_{twitter_tweet_id}"
                            }
                        ).get('Item')
                        if existing_tweet:
                            tweet_item['metadata']['latest_reply_ts'] = existing_tweet['metadata'].get('latest_reply_ts', 0)

                # ===== Incremental Reply Scraping =====
                tweet_age_days = (now_ms - tweet_timestamp_ms) / (1000 * 60 * 60 * 24)
                reply_count = tweet.get('public_metrics', {}).get('reply_count', 0)
                
                if tweet_age_days > REPLY_SCRAPE_MAX_AGE_DAYS:
                    print(f"Skipping replies for tweet {twitter_tweet_id}: too old (age: {tweet_age_days:.1f} days, max: {REPLY_SCRAPE_MAX_AGE_DAYS} days)")
                elif reply_count == 0:
                    print(f"Skipping replies for tweet {twitter_tweet_id}: no replies (count: {reply_count})")
                else:
                    replies = scrape_twitter_replies(twitter_tweet_id, bearer_token)

                    # Filter replies newer than latest_reply_ts
                    latest_ts = tweet_item['metadata'].get('latest_reply_ts', 0)
                    new_replies = [
                        r for r in replies
                        if parse_twitter_timestamp(r.get('created_at', '')) > latest_ts
                    ]

                    for reply in new_replies:
                        reply_id = str(reply.get("id"))
                        reply_timestamp_ms = parse_twitter_timestamp(reply.get("created_at", ""))

                        reply_item = {
                            'platformSourceId': f"twitter#{source_id}",
                            'timestampPostId': f"{reply_timestamp_ms}#twitter_reply_{reply_id}",
                            'postId': f"twitter_reply_{reply_id}",
                            'commentId': reply_id,
                            'sourceId': source_id,
                            'platform': 'twitter',
                            'author': reply.get('author_username', 'unknown'),
                            'content': reply.get('text', ''),
                            'timestamp': reply_timestamp_ms,
                            'url': f"https://twitter.com/{reply.get('author_username', 'i')}/status/{reply_id}",
                            'metadata': {
                                'parent_tweet_id': twitter_tweet_id,
                                'likes': reply.get('public_metrics', {}).get('like_count', 0),
                                'retweets': reply.get('public_metrics', {}).get('retweet_count', 0),
                                'twitter_reply_id': reply_id
                            },
                            'status': 'pending_analysis',
                            'createdAt': now_ms
                        }

                        try:
                            raw_posts_table.put_item(
                                Item=reply_item,
                                ConditionExpression='attribute_not_exists(platformSourceId) AND attribute_not_exists(timestampPostId)'
                            )
                            total_stored += 1
                            # Update latest_reply_ts
                            if reply_timestamp_ms > tweet_item['metadata'].get('latest_reply_ts', 0):
                                tweet_item['metadata']['latest_reply_ts'] = reply_timestamp_ms
                        except ClientError as e:
                            if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
                                print(f"DynamoDB reply write error: {str(e)}")

        # Update lastScrapedAt for all processed sources
        for source_config in twitter_sources:
            update_last_scraped(source_config.get('sourceId'))

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Successfully scraped {total_stored} records from {len(twitter_sources)} Twitter sources',
                'sourcesProcessed': len(twitter_sources),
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
        if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
            print(f"Failed to update lastScrapedAt for {source_id}: {str(e)}")


def parse_twitter_timestamp(timestamp_str: str) -> int:
    """Parse Twitter API timestamp to milliseconds."""
    try:
        if 'T' in timestamp_str:
            dt = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
            return int(dt.timestamp() * 1000)
        dt = datetime.strptime(timestamp_str, '%a %b %d %H:%M:%S %z %Y')
        return int(dt.timestamp() * 1000)
    except Exception as e:
        print(f"Error parsing timestamp '{timestamp_str}': {str(e)}")
        return current_timestamp_ms()


def scrape_twitter_posts(hashtag: str, bearer_token: str) -> List[Dict[str, Any]]:
    try:
        base_url = "https://api.twitter.com/2/tweets/search/recent"
        params = {
            'query': f"#{hashtag} -is:retweet",
            'max_results': 10,
            'tweet.fields': 'created_at,public_metrics,author_id',
            'expansions': 'author_id',
            'user.fields': 'username'
        }
        url = f"{base_url}?{urllib.parse.urlencode(params)}"
        headers = {
            'Authorization': f'Bearer {bearer_token}',
            'User-Agent': 'SentimentMonitorBot/1.0'
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode())

        tweets = []
        tweet_data = data.get('data', [])
        users = {u['id']: u for u in data.get('includes', {}).get('users', [])}

        for tweet in tweet_data:
            author_id = tweet.get('author_id')
            author_username = tweet.get('username')
            if not author_username:
                author = users.get(author_id, {})
                author_username = author.get('username', 'unknown')
            tweets.append({
                'id': tweet.get('id'),
                'text': tweet.get('text', ''),
                'created_at': tweet.get('created_at'),
                'author_username': author_username,
                'public_metrics': tweet.get('public_metrics', {})
            })

        print(f"Scraped {len(tweets)} tweets for hashtag: #{hashtag}")
        return tweets

    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else ''
        print(f"Twitter API HTTP error {e.code}: {error_body}")
        return []
    except Exception as e:
        print(f"Error scraping Twitter: {str(e)}")
        import traceback
        traceback.print_exc()
        return []


def scrape_twitter_replies(tweet_id: str, bearer_token: str) -> List[Dict[str, Any]]:
    try:
        base_url = "https://api.twitter.com/2/tweets/search/recent"
        params = {
            'query': f'conversation_id:{tweet_id}',
            'max_results': 10,
            'tweet.fields': 'created_at,public_metrics,author_id,in_reply_to_user_id',
            'expansions': 'author_id',
            'user.fields': 'username'
        }
        url = f"{base_url}?{urllib.parse.urlencode(params)}"
        headers = {
            'Authorization': f'Bearer {bearer_token}',
            'User-Agent': 'SentimentMonitorBot/1.0'
        }
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode())

        replies = []
        reply_data = data.get('data', [])
        users = {u['id']: u for u in data.get('includes', {}).get('users', [])}

        for reply in reply_data:
            if reply.get('id') == tweet_id:
                continue
            author_id = reply.get('author_id')
            author_username = reply.get('username')
            if not author_username:
                author = users.get(author_id, {})
                author_username = author.get('username', 'unknown')
            replies.append({
                'id': reply.get('id'),
                'text': reply.get('text', ''),
                'created_at': reply.get('created_at'),
                'author_username': author_username,
                'public_metrics': reply.get('public_metrics', {})
            })

        print(f"Scraped {len(replies)} replies for tweet {tweet_id}")
        return replies

    except urllib.error.HTTPError as e:
        error_body = e.read().decode() if e.fp else ''
        print(f"Twitter API HTTP error {e.code}: {error_body}")
        return []
    except Exception as e:
        print(f"Error scraping Twitter replies: {str(e)}")
        return []
