"""
Lambda function for managing social media sources (admin only).
Handles CRUD operations for source configurations.
"""
import json
import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
from decimal import Decimal
import boto3
from botocore.exceptions import ClientError

# Import auth utilities from parent directory
import sys
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser

_project = os.environ.get('PROJECT_NAME', 'hospitality-insights')
_env = os.environ.get('ENVIRONMENT', 'dev')

dynamodb = boto3.resource('dynamodb')
sources_table = dynamodb.Table(os.environ.get('SOURCES_TABLE', f'{_project}-sources-{_env}'))
scheduler = boto3.client('scheduler', region_name=os.environ.get('AWS_REGION', 'us-east-1'))

SCHEDULE_NAME = os.environ.get('SCRAPER_SCHEDULE_NAME', f'{_project}-scraper-schedule-{_env}')

# Valid platforms
VALID_PLATFORMS = ['twitter', 'reddit', 'tripadvisor']
VALID_TYPES = ['api', 'scraping']


def get_scraping_interval() -> str:
    """Fetch the actual scraping interval from EventBridge Scheduler."""
    try:
        response = scheduler.get_schedule(Name=SCHEDULE_NAME)
        expression = response.get('ScheduleExpression', '')
        if expression.startswith('rate('):
            inner = expression[5:-1]
            parts = inner.split()
            if len(parts) == 2:
                value, unit = parts
                unit = unit.rstrip('s')
                return f"{value} {unit}"
        return expression
    except Exception as e:
        print(f"Error fetching schedule: {e}")
        return 'unknown'


def decimal_to_number(obj):
    """Convert Decimal objects to int or float for JSON serialization."""
    if isinstance(obj, list):
        return [decimal_to_number(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: decimal_to_number(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    else:
        return obj


def validate_source(source_data: Dict[str, Any]) -> Optional[str]:
    """
    Validate source configuration data.
    
    Returns:
        Error message if validation fails, None if valid
    """
    # Required fields
    if 'platform' not in source_data:
        return 'platform is required'
    
    if source_data['platform'] not in VALID_PLATFORMS:
        return f'platform must be one of: {", ".join(VALID_PLATFORMS)}'
    
    if 'type' not in source_data:
        return 'type is required'
    
    if source_data['type'] not in VALID_TYPES:
        return f'type must be one of: {", ".join(VALID_TYPES)}'
    
    # Type-specific validation
    if source_data['type'] == 'scraping' and 'url' not in source_data:
        return 'url is required for scraping type'
    
    if source_data['type'] == 'api' and 'apiEndpoint' not in source_data:
        return 'apiEndpoint is required for api type'
    
    # Reddit-specific validation
    if source_data['platform'] == 'reddit' and 'subreddit' not in source_data:
        return 'subreddit is required for Reddit sources'
    
    # Twitter-specific validation
    if source_data['platform'] == 'twitter' and 'hashtag' not in source_data:
        return 'hashtag is required for Twitter sources'
    
    # TripAdvisor-specific validation
    if source_data['platform'] == 'tripadvisor' and 'locationId' not in source_data:
        return 'locationId is required for TripAdvisor sources'
    
    return None


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle source CRUD operations.
    
    Supported operations:
    - GET /admin/sources - List all sources
    - GET /admin/sources/{sourceId} - Get specific source
    - POST /admin/sources - Create new source
    - PUT /admin/sources/{sourceId} - Update source
    - DELETE /admin/sources/{sourceId} - Delete source
    """
    http_method = event.get('httpMethod', '')
    path_parameters = event.get('pathParameters') or {}
    source_id = path_parameters.get('sourceId')

    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        if http_method == 'GET':
            if source_id:
                return get_source(source_id)
            else:
                return list_sources()
        
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            return create_source(body)
        
        elif http_method == 'PUT':
            if not source_id:
                return create_error_response(400, 'sourceId is required')
            body = json.loads(event.get('body', '{}'))
            return update_source(source_id, body)
            return update_source(source_id, body)
        
        elif http_method == 'DELETE':
            if not source_id:
                return create_error_response(400, 'BadRequest', 'sourceId is required')
            return delete_source(source_id)
        
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        print(f'Error processing request: {str(e)}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def list_sources() -> Dict[str, Any]:
    """List all sources."""
    try:
        response = sources_table.scan()
        sources = decimal_to_number(response.get('Items', []))

        # Inject real interval from EventBridge Scheduler
        interval = get_scraping_interval()
        for source in sources:
            source['scrapingInterval'] = interval
        
        return create_response(200, {
            'sources': sources,
            'count': len(sources)
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve sources')


def get_source(source_id: str) -> Dict[str, Any]:
    """Get a specific source by ID."""
    try:
        response = sources_table.get_item(Key={'sourceId': source_id})
        
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        return create_response(200, decimal_to_number(response['Item']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve source')


def create_source(source_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new source."""
    # Validate input
    validation_error = validate_source(source_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Generate source ID
    source_id = str(uuid.uuid4())
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    
    # Build source item
    source_item = {
        'sourceId': source_id,
        'platform': source_data['platform'],
        'type': source_data['type'],
        'enabled': source_data.get('enabled', True),
        'status': 'active',
        'createdAt': timestamp,
        'updatedAt': timestamp
    }
    
    # Add optional fields
    if 'url' in source_data:
        source_item['url'] = source_data['url']
    
    if 'apiEndpoint' in source_data:
        source_item['apiEndpoint'] = source_data['apiEndpoint']
    
    if 'credentialId' in source_data:
        source_item['credentialId'] = source_data['credentialId']
    
    if 'subreddit' in source_data:
        source_item['subreddit'] = source_data['subreddit']
    
    if 'hashtag' in source_data:
        source_item['hashtag'] = source_data['hashtag']
    
    if 'locationId' in source_data:
        source_item['locationId'] = source_data['locationId']
    
    try:
        sources_table.put_item(Item=source_item)
        return create_response(201, decimal_to_number(source_item))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to create source')


def update_source(source_id: str, source_data: Dict[str, Any]) -> Dict[str, Any]:
    """Update an existing source."""
    # Check if source exists
    try:
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        existing_source = response['Item']
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve source')
    
    # Merge with existing data for validation
    merged_data = {**existing_source, **source_data}
    validation_error = validate_source(merged_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Build update expression
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    update_expression = 'SET updatedAt = :updatedAt'
    expression_values = {':updatedAt': timestamp}
    expression_names = {}
    
    # Update allowed fields
    updatable_fields = ['platform', 'type', 'url', 'apiEndpoint', 'credentialId', 
                       'scrapingInterval', 'enabled', 'subreddit', 'hashtag', 'locationId', 'status']
    
    for field in updatable_fields:
        if field in source_data:
            # Use expression attribute names for reserved words
            attr_name = f'#{field}'
            attr_value = f':{field}'
            update_expression += f', {attr_name} = {attr_value}'
            expression_names[attr_name] = field
            expression_values[attr_value] = source_data[field]
    
    try:
        response = sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names if expression_names else None,
            ExpressionAttributeValues=expression_values,
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, decimal_to_number(response['Attributes']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update source')


def delete_source(source_id: str) -> Dict[str, Any]:
    """Delete a source."""
    try:
        # Check if source exists
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        # Delete the source
        sources_table.delete_item(Key={'sourceId': source_id})
        
        return create_response(200, {
            'message': 'Source deleted successfully',
            'sourceId': source_id
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to delete source')
