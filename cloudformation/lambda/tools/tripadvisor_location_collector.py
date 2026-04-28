"""
TripAdvisor Location ID Collector
Standalone utility Lambda. Invoke with an empty event {}.
Searches "{companyName} {city}" (from Brand Configuration) for every US state capital,
collects up to 10 location IDs per city, and returns a test event ready to paste
into the TripAdvisor scraper. Also saves the event to S3.

Required environment variables:
  TRIPADVISOR_SECRET_ID  - Secrets Manager secret ID for the TripAdvisor API key
  CREDENTIAL_ID          - credentialId to embed in the output sources
  OUTPUT_BUCKET          - S3 bucket to save the result
  BRAND_CONFIG_TABLE     - DynamoDB table for brand configuration (companyName used as search brand)
"""
import json
import os
import re
import time
import urllib.request
import urllib.parse
import boto3

SEARCH_URL = "https://api.content.tripadvisor.com/api/v1/location/search"
API_ENDPOINT = "https://api.content.tripadvisor.com/api/v1/location/{location_id}/reviews"
OUTPUT_KEY = "tripadvisor-test-events/scraper_test_event.json"

dynamodb = boto3.resource('dynamodb')

# Brand config cache
_brand_config_cache = None
_brand_config_timestamp = 0
_BRAND_CONFIG_TTL = 300  # 5 minutes


def _load_brand_config() -> dict:
    """Load brand configuration from DynamoDB with caching."""
    global _brand_config_cache, _brand_config_timestamp
    now = time.time()
    if _brand_config_cache and (now - _brand_config_timestamp) < _BRAND_CONFIG_TTL:
        return _brand_config_cache

    table_name = os.environ.get('BRAND_CONFIG_TABLE')
    if not table_name:
        _brand_config_cache = {'companyName': os.environ.get('SEARCH_BRAND', 'AnyBrand')}
        _brand_config_timestamp = now
        return _brand_config_cache

    try:
        table = dynamodb.Table(table_name)
        resp = table.get_item(Key={'configId': 'default'})
        if 'Item' in resp:
            _brand_config_cache = resp['Item']
        else:
            _brand_config_cache = {'companyName': 'AnyBrand'}
        _brand_config_timestamp = now
        return _brand_config_cache
    except Exception as e:
        print(f'Error loading brand config: {e}')
        _brand_config_cache = {'companyName': 'AnyBrand'}
        _brand_config_timestamp = now
        return _brand_config_cache

US_CAPITAL_CITIES = [
    "Montgomery", "Juneau", "Phoenix", "Little Rock", "Sacramento", "Denver",
    "Hartford", "Dover", "Tallahassee", "Atlanta", "Honolulu", "Boise",
    "Springfield", "Indianapolis", "Des Moines", "Topeka", "Frankfort",
    "Baton Rouge", "Augusta", "Annapolis", "Boston", "Lansing", "Saint Paul",
    "Jackson", "Jefferson City", "Helena", "Lincoln", "Carson City", "Concord",
    "Trenton", "Santa Fe", "Albany", "Raleigh", "Bismarck", "Columbus",
    "Oklahoma City", "Salem", "Harrisburg", "Providence", "Columbia", "Pierre",
    "Nashville", "Austin", "Salt Lake City", "Montpelier", "Richmond",
    "Olympia", "Charleston", "Madison", "Cheyenne",
]


def get_api_key() -> str:
    secret_id = os.environ["TRIPADVISOR_SECRET_ID"]
    client = boto3.client("secretsmanager")
    response = client.get_secret_value(SecretId=secret_id)
    secret = response["SecretString"]
    try:
        return json.loads(secret).get("apiKey", secret)
    except json.JSONDecodeError:
        return secret


def slugify(name: str) -> str:
    name = name.lower().strip()
    name = re.sub(r"[^a-z0-9\s-]", "", name)
    name = re.sub(r"\s+", "-", name)
    return re.sub(r"-+", "-", name).strip("-")


def search_locations(city: str, api_key: str, search_brand: str) -> list:
    params = urllib.parse.urlencode({
        "key": api_key,
        "searchQuery": f"{search_brand} {city}",
        "language": "en",
        "category": "hotels",
    })
    try:
        req = urllib.request.Request(
            f"{SEARCH_URL}?{params}",
            headers={"Accept": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode())
            return data.get("data", [])[:10]
    except Exception as e:
        print(f"Error searching {city}: {e}")
        return []


def lambda_handler(event, context):
    api_key = get_api_key()
    credential_id = os.environ["CREDENTIAL_ID"]
    output_bucket = os.environ["OUTPUT_BUCKET"]

    brand_config = _load_brand_config()
    search_brand = brand_config.get('companyName', '') or 'AnyBrand'

    sources = []
    for city in US_CAPITAL_CITIES:
        print(f"Searching: {search_brand} {city}")
        results = search_locations(city, api_key, search_brand)
        print(f"  Found {len(results)} locations")
        for r in results:
            location_id = r.get("location_id")
            name = r.get("name", "")
            if not location_id or not name:
                continue
            sources.append({
                "sourceId": slugify(name),
                "platform": "tripadvisor",
                "apiEndpoint": API_ENDPOINT,
                "locationId": location_id,
                "credentialId": credential_id,
            })

    test_event = {"sources": sources}

    try:
        s3 = boto3.client("s3")
        s3.put_object(
            Bucket=output_bucket,
            Key=OUTPUT_KEY,
            Body=json.dumps(test_event, indent=2),
            ContentType="application/json",
        )
        print(f"Saved to s3://{output_bucket}/{OUTPUT_KEY}")
    except Exception as e:
        print(f"S3 save failed (non-fatal): {e}")

    print(f"Done. {len(sources)} total locations for '{search_brand}'.")
    return test_event
