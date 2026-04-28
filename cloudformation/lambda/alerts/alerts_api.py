"""
Alerts API Lambda Function

Provides API endpoint for retrieving alert history with filtering.
GET /api/alerts
PUT /api/alerts/{id}
DELETE /api/alerts/{id}
"""

import json
import os
from decimal import Decimal
from typing import Dict, Any, List, Optional
from urllib.parse import unquote
import boto3
from boto3.dynamodb.conditions import Key, Attr

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
alerts_table = dynamodb.Table(os.environ['ALERTS_TABLE'])


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle alerts API requests.
    GET /api/alerts - List alerts with filtering
    PUT /api/alerts/{alertId} - Update alert (e.g., resolve)
    DELETE /api/alerts/{alertId} - Delete alert
    """
    print(f"Alerts API request: {json.dumps(event)}")
    
    try:
        http_method = event.get('httpMethod', 'GET')
        path_parameters = event.get('pathParameters') or {}
        
        # DELETE /api/alerts/{alertId} - Delete alert
        if http_method == 'DELETE' and path_parameters.get('id'):
            alert_id = unquote(path_parameters['id'])
            
            result = delete_alert(alert_id)
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Headers': 'Content-Type,Authorization',
                    'Access-Control-Allow-Methods': 'GET,PUT,DELETE,OPTIONS'
                },
                'body': json.dumps(result, default=decimal_default)
            }
        
        # PUT /api/alerts/{alertId} - Update alert
        if http_method == 'PUT' and path_parameters.get('id'):
            alert_id = unquote(path_parameters['id'])
            body = json.loads(event.get('body', '{}'))
            
            result = update_alert(alert_id, body)
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*',
                    'Access-Control-Allow-Headers': 'Content-Type,Authorization',
                    'Access-Control-Allow-Methods': 'GET,PUT,DELETE,OPTIONS'
                },
                'body': json.dumps(result, default=decimal_default)
            }
        
        # GET /api/alerts - List alerts
        # Extract query parameters
        query_params = event.get('queryStringParameters') or {}
        
        platform = query_params.get('platform')
        issue_type = query_params.get('issueType')
        severity = query_params.get('severity')
        status = query_params.get('status')  # No default - fetch all statuses if not specified
        start_time = query_params.get('startTime')
        end_time = query_params.get('endTime')
        limit = int(query_params.get('limit', '50'))
        last_key = query_params.get('lastKey')
        
        # Query alerts
        alerts = query_alerts(
            platform=platform,
            issue_type=issue_type,
            severity=severity,
            status=status,
            start_time=int(start_time) if start_time else None,
            end_time=int(end_time) if end_time else None,
            limit=limit,
            last_key=last_key
        )
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type,Authorization',
                'Access-Control-Allow-Methods': 'GET,PUT,DELETE,OPTIONS'
            },
            'body': json.dumps(alerts, default=decimal_default)
        }
    
    except Exception as e:
        print(f"Error processing alerts API request: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }


def query_alerts(
    platform: Optional[str] = None,
    issue_type: Optional[str] = None,
    severity: Optional[str] = None,
    status: Optional[str] = None,
    start_time: Optional[int] = None,
    end_time: Optional[int] = None,
    limit: int = 50,
    last_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    Query alerts with filtering and pagination.
    """
    # Build query parameters
    query_kwargs = {
        'Limit': min(limit, 100)  # Cap at 100
    }
    
    # Add pagination token if provided
    if last_key:
        try:
            query_kwargs['ExclusiveStartKey'] = json.loads(last_key)
        except:
            pass
    
    # If platform is specified, use GSI
    if platform:
        if start_time and end_time:
            query_kwargs['IndexName'] = 'platform-timestamp-index'
            query_kwargs['KeyConditionExpression'] = Key('platform').eq(platform) & Key('timestamp').between(start_time, end_time)
        elif start_time:
            query_kwargs['IndexName'] = 'platform-timestamp-index'
            query_kwargs['KeyConditionExpression'] = Key('platform').eq(platform) & Key('timestamp').gte(start_time)
        elif end_time:
            query_kwargs['IndexName'] = 'platform-timestamp-index'
            query_kwargs['KeyConditionExpression'] = Key('platform').eq(platform) & Key('timestamp').lte(end_time)
        else:
            query_kwargs['IndexName'] = 'platform-timestamp-index'
            query_kwargs['KeyConditionExpression'] = Key('platform').eq(platform)
        
        response = alerts_table.query(**query_kwargs)
    else:
        # Scan if no platform specified (less efficient)
        response = alerts_table.scan(**query_kwargs)
    
    items = response.get('Items', [])
    
    # Apply additional filters
    filtered_items = []
    for item in items:
        if issue_type and item.get('issueType') != issue_type:
            continue
        if severity and item.get('severity') != severity:
            continue
        if status and item.get('status') != status:
            continue
        if start_time and item.get('timestamp', 0) < start_time:
            continue
        if end_time and item.get('timestamp', 0) > end_time:
            continue
        
        filtered_items.append(item)
    
    # Sort by timestamp descending (most recent first)
    filtered_items.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
    
    # Build response
    result = {
        'alerts': filtered_items,
        'count': len(filtered_items),
        'filters': {
            'platform': platform,
            'issueType': issue_type,
            'severity': severity,
            'status': status,
            'startTime': start_time,
            'endTime': end_time
        }
    }
    
    # Add pagination token if more results available
    if 'LastEvaluatedKey' in response:
        result['lastKey'] = json.dumps(response['LastEvaluatedKey'], default=decimal_default)
    
    return result


def update_alert(alert_id: str, updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Update an alert (e.g., resolve it).
    """
    # Parse alertId to get timestamp (format: platform#type#timestamp)
    parts = alert_id.split('#')
    if len(parts) != 3:
        raise ValueError(f"Invalid alertId format: {alert_id}")
    
    timestamp = int(parts[2])
    
    # Build update expression
    update_expr_parts = []
    expr_attr_values = {}
    expr_attr_names = {}
    
    if 'status' in updates:
        update_expr_parts.append('#status = :status')
        expr_attr_names['#status'] = 'status'
        expr_attr_values[':status'] = updates['status']
    
    if 'notes' in updates:
        update_expr_parts.append('#notes = :notes')
        expr_attr_names['#notes'] = 'notes'
        expr_attr_values[':notes'] = updates['notes']
    
    if not update_expr_parts:
        raise ValueError("No valid updates provided")
    
    update_expression = 'SET ' + ', '.join(update_expr_parts)
    
    # Update the item
    response = alerts_table.update_item(
        Key={
            'alertId': alert_id,
            'timestamp': timestamp
        },
        UpdateExpression=update_expression,
        ExpressionAttributeNames=expr_attr_names,
        ExpressionAttributeValues=expr_attr_values,
        ReturnValues='ALL_NEW'
    )
    
    return {
        'alert': response.get('Attributes', {}),
        'message': 'Alert updated successfully'
    }


def delete_alert(alert_id: str) -> Dict[str, Any]:
    """
    Delete an alert permanently.
    """
    # Parse alertId to get timestamp (format: platform#type#timestamp)
    parts = alert_id.split('#')
    if len(parts) != 3:
        raise ValueError(f"Invalid alertId format: {alert_id}")
    
    timestamp = int(parts[2])
    
    # Delete the item
    alerts_table.delete_item(
        Key={
            'alertId': alert_id,
            'timestamp': timestamp
        }
    )
    
    return {
        'message': 'Alert deleted successfully',
        'alertId': alert_id
    }


def decimal_default(obj):
    """JSON serializer for Decimal objects."""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
