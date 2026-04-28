"""
Scraper orchestrator Lambda function.
Queries Sources table and returns enabled sources for Step Functions to process.
"""
import json
import boto3
import os
from decimal import Decimal
from typing import Dict, List, Any

dynamodb = boto3.resource('dynamodb')


def decimal_default(obj):
    """JSON serializer for Decimal objects."""
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def get_table_name(table_suffix: str) -> str:
    """Get DynamoDB table name from environment."""
    project_name = os.environ.get('PROJECT_NAME', 'hospitality-insights')
    environment = os.environ.get('ENVIRONMENT', 'dev')
    return f"{project_name}-{table_suffix}-{environment}"


def get_platform_credentials() -> Dict[str, str]:
    """Get credential IDs for each platform from platform-config table."""
    platform_config_table = dynamodb.Table(get_table_name('platform-config'))
    try:
        response = platform_config_table.scan()
        credentials = {}
        for item in response.get('Items', []):
            platform = item.get('platform', '').lower()
            credential_id = item.get('credentialId', '')
            if platform and credential_id:
                credentials[platform] = credential_id
        return credentials
    except Exception as e:
        print(f"Error querying platform credentials: {str(e)}")
        return {}


def get_enabled_sources(scraping_interval: str = None) -> List[Dict[str, Any]]:
    """Query DynamoDB for enabled sources, optionally filtered by interval."""
    sources_table = dynamodb.Table(get_table_name('sources'))
    try:
        if scraping_interval:
            response = sources_table.scan(
                FilterExpression='enabled = :enabled AND scrapingInterval = :interval',
                ExpressionAttributeValues={
                    ':enabled': True,
                    ':interval': scraping_interval
                }
            )
        else:
            response = sources_table.scan(
                FilterExpression='enabled = :enabled',
                ExpressionAttributeValues={':enabled': True}
            )

        sources = response.get('Items', [])
        platform_credentials = get_platform_credentials()

        # Enrich TripAdvisor sources with credentialId from platform config
        for source in sources:
            platform = source.get('platform', '').lower()
            credential_id = source.get('credentialId', '')
            if platform == 'tripadvisor' and not credential_id:
                if 'tripadvisor' in platform_credentials:
                    source['credentialId'] = platform_credentials['tripadvisor']
                    print(f"Added credentialId to TripAdvisor source {source.get('sourceId')}: {platform_credentials['tripadvisor']}")

        return sources
    except Exception as e:
        print(f"Error querying sources: {str(e)}")
        return []


def lambda_handler(event, context):
    """
    Returns list of enabled sources for Step Functions to process.

    Event structure:
    {
        "action": "list_sources",
        "scrapingInterval": "15min" (optional)
    }
    """
    try:
        scraping_interval = event.get('scrapingInterval')
        enabled_sources = get_enabled_sources(scraping_interval)

        platforms = {'twitter': False, 'reddit': False, 'tripadvisor': False}
        for source in enabled_sources:
            platform = source.get('platform', '').lower()
            if platform in platforms:
                platforms[platform] = True

        print(f"Found {len(enabled_sources)} enabled sources")
        print(f"Platforms enabled: {platforms}")

        return {
            'statusCode': 200,
            'sources': enabled_sources,
            'platforms': platforms,
            'count': len(enabled_sources)
        }

    except Exception as e:
        print(f"Orchestrator error: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e)
        }
