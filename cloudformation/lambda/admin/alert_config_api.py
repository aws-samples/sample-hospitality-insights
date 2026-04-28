"""
Lambda function for managing alert configurations (admin only).
Handles CRUD operations for alert thresholds and routing rules.
"""
import json
import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
import boto3
from botocore.exceptions import ClientError

# Import auth utilities from parent directory
import sys
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
alert_config_table = dynamodb.Table(os.environ.get('ALERT_CONFIG_TABLE', f"{os.environ.get('PROJECT_NAME', 'hospitality-insights')}-alert-config-{os.environ.get('ENVIRONMENT', 'dev')}"))

VALID_SEVERITIES = ['low', 'medium', 'high']
VALID_PLATFORMS = ['twitter', 'reddit', 'linkedin', 'all']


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


def validate_alert_config(config_data: Dict[str, Any]) -> Optional[str]:
    """
    Validate alert configuration data.
    
    Returns:
        Error message if validation fails, None if valid
    """
    if 'name' not in config_data:
        return 'name is required'
    
    if not config_data['name'].strip():
        return 'name cannot be empty'
    
    # Validate threshold if provided
    if 'threshold' in config_data:
        threshold = config_data['threshold']
        
        if not isinstance(threshold, dict):
            return 'threshold must be an object'
        
        # Validate negative sentiment percentage
        if 'negativeSentimentPercentage' in threshold:
            value = threshold['negativeSentimentPercentage']
            if not isinstance(value, (int, float)) or value < 0 or value > 100:
                return 'negativeSentimentPercentage must be between 0 and 100'
        
        # Validate spike percentage
        if 'spikePercentage' in threshold:
            value = threshold['spikePercentage']
            if not isinstance(value, (int, float)) or value < 0:
                return 'spikePercentage must be a positive number'
        
        # Validate time window
        if 'timeWindowMinutes' in threshold:
            value = threshold['timeWindowMinutes']
            if not isinstance(value, int) or value < 1:
                return 'timeWindowMinutes must be a positive integer'
        
        # Validate minimum posts
        if 'minimumPosts' in threshold:
            value = threshold['minimumPosts']
            if not isinstance(value, int) or value < 1:
                return 'minimumPosts must be a positive integer'
    
    # Validate routing if provided
    if 'routing' in config_data:
        routing = config_data['routing']
        
        if not isinstance(routing, dict):
            return 'routing must be an object'
        
        # Validate severity routing
        if 'bySeverity' in routing:
            by_severity = routing['bySeverity']
            if not isinstance(by_severity, dict):
                return 'routing.bySeverity must be an object'
            
            for severity, sns_topic in by_severity.items():
                if severity not in VALID_SEVERITIES:
                    return f'invalid severity: {severity}. Must be one of: {", ".join(VALID_SEVERITIES)}'
                if not isinstance(sns_topic, str):
                    return f'SNS topic for severity {severity} must be a string'
        
        # Validate platform routing
        if 'byPlatform' in routing:
            by_platform = routing['byPlatform']
            if not isinstance(by_platform, dict):
                return 'routing.byPlatform must be an object'
            
            for platform, sns_topic in by_platform.items():
                if platform not in VALID_PLATFORMS:
                    return f'invalid platform: {platform}. Must be one of: {", ".join(VALID_PLATFORMS)}'
                if not isinstance(sns_topic, str):
                    return f'SNS topic for platform {platform} must be a string'
    
    return None


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle alert configuration CRUD operations.
    
    Supported operations:
    - GET /api/admin/alerts/config - List all alert configurations
    - GET /api/admin/alerts/config/{configId} - Get specific configuration
    - POST /api/admin/alerts/config - Create new configuration
    - PUT /api/admin/alerts/config/{configId} - Update configuration
    - DELETE /api/admin/alerts/config/{configId} - Delete configuration
    """
    
    http_method = event.get('httpMethod', '')
    path_parameters = event.get('pathParameters') or {}
    config_id = path_parameters.get('configId')

    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        if http_method == 'GET':
            if config_id:
                return get_alert_config(config_id)
            else:
                return list_alert_configs()
        
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            return create_alert_config(body)
        
        elif http_method == 'PUT':
            if not config_id:
                return create_error_response(400, 'BadRequest', 'configId is required')
            body = json.loads(event.get('body', '{}'))
            return update_alert_config(config_id, body)
        
        elif http_method == 'DELETE':
            if not config_id:
                return create_error_response(400, 'BadRequest', 'configId is required')
            return delete_alert_config(config_id)
        
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        print(f'Error processing request: {str(e)}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def list_alert_configs() -> Dict[str, Any]:
    """List all alert configurations."""
    try:
        response = alert_config_table.scan()
        configs = decimal_to_number(response.get('Items', []))
        
        return create_response(200, {
            'configs': configs,
            'count': len(configs)
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve alert configurations')


def get_alert_config(config_id: str) -> Dict[str, Any]:
    """Get a specific alert configuration by ID."""
    try:
        response = alert_config_table.get_item(Key={'configId': config_id})
        
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Alert configuration {config_id} not found')
        
        return create_response(200, decimal_to_number(response['Item']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve alert configuration')


def create_alert_config(config_data: Dict[str, Any]) -> Dict[str, Any]:
    """Create a new alert configuration."""
    # Validate input
    validation_error = validate_alert_config(config_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Generate config ID
    config_id = str(uuid.uuid4())
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    
    # Build config item with defaults
    config_item = {
        'configId': config_id,
        'name': config_data['name'].strip(),
        'enabled': config_data.get('enabled', True),
        'threshold': config_data.get('threshold', {
            'negativeSentimentPercentage': 60,
            'spikePercentage': 50,
            'timeWindowMinutes': 15,
            'minimumPosts': 10
        }),
        'routing': config_data.get('routing', {
            'bySeverity': {},
            'byPlatform': {}
        }),
        'createdAt': timestamp,
        'updatedAt': timestamp
    }
    
    try:
        alert_config_table.put_item(Item=config_item)
        return create_response(201, decimal_to_number(config_item))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to create alert configuration')


def update_alert_config(config_id: str, config_data: Dict[str, Any]) -> Dict[str, Any]:
    """Update an existing alert configuration."""
    # Check if config exists
    try:
        response = alert_config_table.get_item(Key={'configId': config_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Alert configuration {config_id} not found')
        
        existing_config = response['Item']
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve alert configuration')
    
    # Merge with existing data for validation
    merged_data = {**existing_config, **config_data}
    validation_error = validate_alert_config(merged_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Build update expression
    timestamp = int(datetime.utcnow().timestamp() * 1000)
    update_expression = 'SET updatedAt = :updatedAt'
    expression_values = {':updatedAt': timestamp}
    expression_names = {}
    
    # Update allowed fields
    updatable_fields = ['name', 'enabled', 'threshold', 'routing']
    
    for field in updatable_fields:
        if field in config_data:
            attr_name = f'#{field}'
            attr_value = f':{field}'
            update_expression += f', {attr_name} = {attr_value}'
            expression_names[attr_name] = field
            expression_values[attr_value] = config_data[field]
    
    try:
        response = alert_config_table.update_item(
            Key={'configId': config_id},
            UpdateExpression=update_expression,
            ExpressionAttributeNames=expression_names if expression_names else None,
            ExpressionAttributeValues=expression_values,
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, decimal_to_number(response['Attributes']))
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update alert configuration')


def delete_alert_config(config_id: str) -> Dict[str, Any]:
    """Delete an alert configuration."""
    try:
        # Check if config exists
        response = alert_config_table.get_item(Key={'configId': config_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Alert configuration {config_id} not found')
        
        # Delete the config
        alert_config_table.delete_item(Key={'configId': config_id})
        
        return create_response(200, {
            'message': 'Alert configuration deleted successfully',
            'configId': config_id
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to delete alert configuration')
