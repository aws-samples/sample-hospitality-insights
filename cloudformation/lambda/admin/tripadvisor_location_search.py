"""
TripAdvisor Location Search API
GET /admin/tripadvisor/location-search?q=<query>
Returns matching TripAdvisor locations for a search query.
Reuses the same API key lookup logic as the scraper.
"""
import json
import os
import urllib.request
import urllib.parse
import boto3

SEARCH_URL = "https://api.content.tripadvisor.com/api/v1/location/search"
API_ENDPOINT = "https://api.content.tripadvisor.com/api/v1/location/{location_id}/reviews"

secretsmanager = boto3.client('secretsmanager')
_api_key_cache = None


def get_api_key() -> str | None:
    global _api_key_cache
    if _api_key_cache:
        return _api_key_cache
    try:
        project_name = os.environ.get('PROJECT_NAME', 'hospitality-insights')
        environment = os.environ.get('ENVIRONMENT', 'prod')
        prefix = f"{project_name}/{environment}/tripadvisor"
        response = secretsmanager.list_secrets(
            Filters=[{'Key': 'name', 'Values': [prefix]}],
            MaxResults=1
        )
        secrets = response.get('SecretList', [])
        if not secrets:
            return None
        secret_id = secrets[0]['Name']
        resp = secretsmanager.get_secret_value(SecretId=secret_id)
        secret = resp['SecretString']
        try:
            _api_key_cache = json.loads(secret).get('apiKey', secret)
        except json.JSONDecodeError:
            _api_key_cache = secret
        return _api_key_cache
    except Exception as e:
        print(f"Error retrieving API key: {e}")
        return None


def cors_response(status_code: int, body: dict) -> dict:
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        },
        'body': json.dumps(body)
    }


def lambda_handler(event, context):
    params = event.get('queryStringParameters') or {}
    query = params.get('q', '').strip()

    if not query:
        return cors_response(400, {'error': 'Missing search query parameter: q'})

    api_key = get_api_key()
    if not api_key:
        return cors_response(500, {'error': 'TripAdvisor API key not available'})

    try:
        search_params = urllib.parse.urlencode({
            'key': api_key,
            'searchQuery': query,
            'language': 'en',
            'category': 'hotels',
        })
        req = urllib.request.Request(
            f"{SEARCH_URL}?{search_params}",
            headers={'Accept': 'application/json'},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())

        results = []
        for item in data.get('data', [])[:20]:
            location_id = item.get('location_id')
            name = item.get('name', '')
            if not location_id or not name:
                continue
            address = item.get('address_obj', {})
            results.append({
                'locationId': location_id,
                'name': name,
                'address': ', '.join(filter(None, [
                    address.get('street1'),
                    address.get('city'),
                    address.get('state'),
                    address.get('country'),
                ])),
                'apiEndpoint': API_ENDPOINT,
            })

        return cors_response(200, {'results': results})

    except Exception as e:
        print(f"Search error: {e}")
        return cors_response(500, {'error': str(e)})
