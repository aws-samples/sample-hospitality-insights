"""
Lambda function for managing keywords and hashtags (admin only).
Handles CRUD operations for keyword/hashtag configurations.
"""
import json
import os
import uuid
import re
from datetime import datetime
from typing import Dict, Any, Optional
from decimal import Decimal
import boto3
from botocore.exceptions import ClientError

# Import auth utilities from parent directory
import sys
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser

dynamodb = boto3.resource('dynamodb')
keywords_table = dynamodb.Table(os.environ.get('KEYWORDS_TABLE', f"{os.environ.get('PROJECT_NAME', 'hospitality-insights')}-keywords-{os.environ.get('ENVIRONMENT', 'dev')}"))

VALID_TYPES = ['keyword', 'hashtag']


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


def validate_keyword(keyword_data: Dict[str, Any]) -> Optional[str]:
    """
    Validate keyword/hashtag data.
    
    Returns:
        Error message if validation fails, None if valid
    """
    if 'type' not in keyword_data:
        return 'type is required (keyword or hashtag)'
    
    if keyword_data['type'] not in VALID_TYPES:
        return f'type must be one of: {", ".join(VALID_TYPES)}'
    
    if 'value' not in keyword_data:
        return 'value is required'
    
    value = keyword_data['value'].strip()
    if not value:
        return 'value cannot be empty'
    
    # Validate no special characters except # for hashtags
    if keyword_data['type'] == 'hashtag':
        # Remove leading # if present for validation
        clean_value = value.lstrip('#')
        if not re.match(r'^[a-zA-Z0-9_]+$', clean_value):
            return 'hashtag can only contain letters, numbers, and underscores'
    else:
        # Keywords can have spaces but no special characters
        if not re.match(r'^[a-zA-Z0-9_ ]+$', value):
            return 'keyword can only contain letters, numbers, spaces, and underscores'
    
    if 'category' in keyword_data:
        category = keyword_data['category'].strip()
        if not re.match(r'^[a-zA-Z0-9_ ]+$', category):
            return 'category can only contain letters, numbers, spaces, and underscores'
    
    return None


def normalize_hashtag(value: str) -> str:
    """
    Normalize hashtag by ensuring it starts with #.
    
    Args:
        value: Hashtag value
    
    Returns:
        Normalized hashtag with # prefix
    """
    value = value.strip()
    if not value.startswith('#'):
        return f'#{value}'
    return value


def check_duplicate(value: str, keyword_type: str, exclude_id: str = None) -> bool:
    """
    Check if a keyword/hashtag value already exists.
    
    Args:
        value: The value to check
        keyword_type: Type (keyword or hashtag)
        exclude_id: Optional keyword ID to exclude from check (for updates)
    
    Returns:
        True if duplicate exists, False otherwise
    """
    try:
        # Scan for matching value and type
        response = keywords_table.scan(
            FilterExpression='#v = :value AND #t = :type',
            ExpressionAttributeNames={
                '#v': 'value',
                '#t': 'type'
            },
            ExpressionAttributeValues={
                ':value': value,
                ':type': keyword_type
            }
        )
        
        items = response.get('Items', [])
        
        # If exclude_id provided, filter it out
        if exclude_id:
            items = [item for item in items if item['keywordId'] != exclude_id]
        
        return len(items) > 0
    
    except ClientError:
        # If check fails, assume no duplicate to allow operation
        return False


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle keyword/hashtag CRUD operations.
    
    Supported operations:
    - GET /api/admin/keywords - List all keywords/hashtags
    - GET /api/admin/keywords/{keywordId} - Get specific keyword/hashtag
    - POST /api/admin/keywords - Create new keyword/hashtag
    - PUT /api/admin/keywords/{keywordId} - Update keyword/hashtag
    - DELETE /api/admin/keywords/{keywordId} - Delete keyword/hashtag
    """
    
    http_method = event.get('httpMethod', '')
    path_parameters = event.get('pathParameters') or {}
    keyword_id = path_parameters.get('keywordId')

    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        if http_method == 'GET':
            if keyword_id:
                return get_keyword(keyword_id)
            else:
                return list_keywords(event.get('queryStringParameters') or {})
        
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            return create_keyword(body)
        
        elif http_method == 'PUT':
            if not keyword_id:
                return create_error_response(400, 'BadRequest', 'keywordId is required')
            body = json.loads(event.get('body', '{}'))
            return update_keyword(keyword_id, body)
        
        elif http_method == 'DELETE':
            if not keyword_id:
                return create_error_response(400, 'BadRequest', 'keywordId is required')
            return delete_keyword(keyword_id)
        
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        print(f'Error processing request: {str(e)}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def list_keywords(query_params: Dict[str, str]) -> Dict[str, Any]:
    """List all keywords/hashtags with optional filtering."""
    try:
        # Check for type filter
        keyword_type = query_params.get('type')
        
        if keyword_type and keyword_type in VALID_TYPES:
            # Filter by type
            response = keywords_table.scan(
                FilterExpression='#t = :type',
                ExpressionAttributeNames={'#t': 'type'},
                ExpressionAttributeValues={':type': keyword_type}
            )
        else:
            # Get all
            response = keywords_table.scan()
        
        keywords = decimal_to_number(response.get('Items', []))
        
        # Sort by match count (descending) then by value
        keywords.sort(key=lambda x: (-x.get('matchCount', 0), x.get('value', '')))
        
        return create_response(200, {
            'keywords': keywords,
            'count': len(keywords)
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve keywords')


def get_keyword(keyword_id: str) -> Dict[str, Any]:
    """Get a specific keyword/hashtag by ID."""
    try:
        response = keywords_table.get_item(Key={'keywordId': keyword_id})
        
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Keyword {keyword_id} not found')
        
        return create_response(200, decimal_to_number(response['Item']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve keyword')


def create_keyword(keyword_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new keyword/hashtag."""
    # Validate input
    validation_error = validate_keyword(keyword_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Normalize hashtag
    value = keyword_data['value'].strip()
    if keyword_data['type'] == 'hashtag':
        value = normalize_hashtag(value)
    
    # Check for duplicates
    if check_duplicate(value, keyword_data['type']):
        return create_error_response(409, 'Conflict', f'{keyword_data["type"]} "{value}" already exists')
    
    # Generate keyword ID
    keyword_id = str(uuid.uuid4())
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    
    # Build keyword item
    keyword_item = {
        'keywordId': keyword_id,
        'type': keyword_data['type'],
        'value': value,
        'category': keyword_data.get('category', 'general'),
        'enabled': keyword_data.get('enabled', True),
        'matchCount': 0,
        'createdAt': timestamp,
        'updatedAt': timestamp
    }
    
    try:
        keywords_table.put_item(Item=keyword_item)
        return create_response(201, decimal_to_number(keyword_item))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to create keyword')


def update_keyword(keyword_id: str, keyword_data: Dict[str, Any]) -> Dict[str, Any]:
    """Update an existing keyword/hashtag."""
    # Check if keyword exists
    try:
        response = keywords_table.get_item(Key={'keywordId': keyword_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Keyword {keyword_id} not found')
        
        existing_keyword = response['Item']
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve keyword')
    
    # Merge with existing data for validation
    merged_data = {**existing_keyword, **keyword_data}
    validation_error = validate_keyword(merged_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Normalize hashtag if value is being updated
    if 'value' in keyword_data:
        value = keyword_data['value'].strip()
        if merged_data['type'] == 'hashtag':
            value = normalize_hashtag(value)
        keyword_data['value'] = value
        
        # Check for duplicates (excluding current keyword)
        if check_duplicate(value, merged_data['type'], keyword_id):
            return create_error_response(409, 'Conflict', f'{merged_data["type"]} "{value}" already exists')
    
    # Build update expression
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    update_expression = 'SET updatedAt = :updatedAt'
    expression_values = {':updatedAt': timestamp}
    expression_names = {}
    
    # Update allowed fields
    updatable_fields = ['value', 'category', 'enabled']
    
    for field in updatable_fields:
        if field in keyword_data:
            attr_name = f'#{field}'
            attr_value = f':{field}'
            update_expression += f', {attr_name} = {attr_value}'
            expression_names[attr_name] = field
            expression_values[attr_value] = keyword_data[field]
    
    try:
        response = keywords_table.update_item(
            Key={'keywordId': keyword_id},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names if expression_names else None,
            ExpressionAttributeValues=expression_values,
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, decimal_to_number(response['Attributes']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update keyword')


def delete_keyword(keyword_id: str) -> Dict[str, Any]:
    """Delete a keyword/hashtag."""
    try:
        # Check if keyword exists
        response = keywords_table.get_item(Key={'keywordId': keyword_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Keyword {keyword_id} not found')
        
        # Delete the keyword
        keywords_table.delete_item(Key={'keywordId': keyword_id})
        
        return create_response(200, {
            'message': 'Keyword deleted successfully',
            'keywordId': keyword_id
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to delete keyword')
