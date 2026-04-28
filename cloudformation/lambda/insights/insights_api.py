"""
Insights API Lambda Function

Provides API endpoints for triggering insights generation and retrieving results.
"""

import json
import os
import boto3
from decimal import Decimal
from typing import Dict, Any

from table_resolver import get_insights_table

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
stepfunctions = boto3.client('stepfunctions')

INSIGHTS_STATE_MACHINE_ARN = os.environ['INSIGHTS_STATE_MACHINE_ARN']


def decimal_default(obj):
    """JSON serializer for Decimal objects."""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def create_response(status_code: int, body: Any) -> Dict[str, Any]:
    """Create standardized API response."""
    return {
        'statusCode': status_code,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
            'Access-Control-Allow-Methods': 'GET,POST,OPTIONS'
        },
        'body': json.dumps(body, default=decimal_default)
    }


def trigger_insights_generation(start_time: int, end_time: int, sentiment: str = None) -> Dict[str, Any]:
    """Trigger Step Functions state machine to generate insights."""
    
    # Start Step Functions execution
    execution_input = {
        'startTime': start_time,
        'endTime': end_time
    }
    if sentiment:
        execution_input['sentiment'] = sentiment
    
    execution_response = stepfunctions.start_execution(
        stateMachineArn=INSIGHTS_STATE_MACHINE_ARN,
        input=json.dumps(execution_input)
    )
    
    return {
        'executionArn': execution_response['executionArn'],
        'status': 'processing',
        'message': 'Insights generation started'
    }


def get_insight(post_id: str) -> Dict[str, Any]:
    """Retrieve insight for a specific post."""
    table = get_insights_table()
    
    response = table.get_item(Key={'postId': post_id})
    
    if 'Item' not in response:
        return None
    
    return response['Item']


def list_insights(limit: int = 10, last_key: str = None, sentiment_filter: str = None, start_time: int = None, end_time: int = None) -> Dict[str, Any]:
    """List insights with brief summaries, optionally filtered by date range and sentiment. Supports server-side pagination."""
    table = get_insights_table()
    
    # Get total count (only on first page request)
    total_count = None
    if not last_key:
        # Count total items
        count_kwargs = {'Select': 'COUNT'}
        
        # Build filter expression
        filter_parts = []
        expr_attr_names = {}
        expr_attr_values = {}
        
        if start_time and end_time:
            filter_parts.append('#ts BETWEEN :start AND :end')
            expr_attr_names['#ts'] = 'timestamp'
            expr_attr_values[':start'] = start_time
            expr_attr_values[':end'] = end_time
        
        if sentiment_filter and sentiment_filter != 'all':
            filter_parts.append('sentimentType = :sentiment')
            expr_attr_values[':sentiment'] = sentiment_filter
        
        if filter_parts:
            count_kwargs['FilterExpression'] = ' AND '.join(filter_parts)
            if expr_attr_names:
                count_kwargs['ExpressionAttributeNames'] = expr_attr_names
            if expr_attr_values:
                count_kwargs['ExpressionAttributeValues'] = expr_attr_values
        
        total_count = 0
        while True:
            count_response = table.scan(**count_kwargs)
            total_count += count_response.get('Count', 0)
            if 'LastEvaluatedKey' not in count_response:
                break
            count_kwargs['ExclusiveStartKey'] = count_response['LastEvaluatedKey']
    
    # Build scan parameters
    scan_kwargs = {
        'Limit': limit * 3  # Fetch more to account for sorting and filtering
    }
    
    # Build filter expression for data fetch
    filter_parts = []
    expr_attr_names = {}
    expr_attr_values = {}
    
    if start_time and end_time:
        filter_parts.append('#ts BETWEEN :start AND :end')
        expr_attr_names['#ts'] = 'timestamp'
        expr_attr_values[':start'] = start_time
        expr_attr_values[':end'] = end_time
    
    if sentiment_filter and sentiment_filter != 'all':
        filter_parts.append('sentimentType = :sentiment')
        expr_attr_values[':sentiment'] = sentiment_filter
    
    if filter_parts:
        scan_kwargs['FilterExpression'] = ' AND '.join(filter_parts)
        if expr_attr_names:
            scan_kwargs['ExpressionAttributeNames'] = expr_attr_names
        if expr_attr_values:
            scan_kwargs['ExpressionAttributeValues'] = expr_attr_values
    
    # Add pagination token if provided
    if last_key:
        try:
            scan_kwargs['ExclusiveStartKey'] = json.loads(last_key)
        except:
            pass  # Invalid key, ignore
    
    # Fetch items
    items = []
    dynamo_last_key = None
    
    # Keep fetching until we have enough items or run out of data
    while len(items) < limit:
        response = table.scan(**scan_kwargs)
        items.extend(response.get('Items', []))
        
        dynamo_last_key = response.get('LastEvaluatedKey')
        
        # No more items available
        if not dynamo_last_key:
            break
        
        # Set up for next iteration
        scan_kwargs['ExclusiveStartKey'] = dynamo_last_key
    
    # Sort by post timestamp descending (most recent posts first)
    items.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
    
    # Limit to requested page size
    page_items = items[:limit]
    has_more = len(items) > limit or dynamo_last_key is not None
    
    # Create brief summaries for list view
    summaries = []
    for item in page_items:
        # Truncate content for preview
        content = item.get('content', '')
        content_preview = content[:100] + '...' if len(content) > 100 else content
        
        summaries.append({
            'postId': item.get('postId'),
            'topic': item.get('topic', 'No topic'),
            'contentPreview': content_preview,
            'author': item.get('author'),
            'platform': item.get('platform'),
            'sentimentType': item.get('sentimentType'),
            'timestamp': item.get('timestamp'),
            'commentCount': item.get('commentCount', 0),
            'generatedAt': item.get('generatedAt'),
            'url': item.get('url')
        })
    
    result = {
        'insights': summaries,
        'count': len(summaries),
        'hasMore': has_more
    }
    
    # Include total count on first page
    if total_count is not None:
        result['totalCount'] = total_count
    
    # Include next page token if there are more items
    if has_more and dynamo_last_key:
        result['nextKey'] = json.dumps(dynamo_last_key, default=decimal_default)
    
    return result


def lambda_handler(event, context):
    """
    Handle insights API requests.
    
    POST /api/insights - Trigger insights generation
    GET /api/insights/{postId} - Get insight for specific post
    GET /api/insights - List recent insights
    """
    try:
        http_method = event.get('httpMethod', '')
        path = event.get('path', '')
        path_parameters = event.get('pathParameters') or {}
        
        print(f"Insights API request: {http_method} {path}")
        
        # POST /api/insights - Trigger generation
        if http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            start_time = body.get('startTime')
            end_time = body.get('endTime')
            sentiment = body.get('sentiment')
            
            if not start_time or not end_time:
                return create_response(400, {
                    'error': 'Missing required parameters: startTime, endTime'
                })
            
            result = trigger_insights_generation(start_time, end_time, sentiment)
            return create_response(200, result)
        
        # GET /api/insights/{postId} - Get specific insight
        elif http_method == 'GET' and path_parameters.get('id'):
            post_id = path_parameters['id']
            insight = get_insight(post_id)
            
            if not insight:
                return create_response(404, {
                    'error': 'Insight not found'
                })
            
            return create_response(200, insight)
        
        # GET /api/insights - List insights
        elif http_method == 'GET':
            query_params = event.get('queryStringParameters') or {}
            limit = int(query_params.get('limit', '10'))
            last_key = query_params.get('lastKey')
            sentiment_filter = query_params.get('sentiment')
            start_time = int(query_params.get('startTime')) if query_params.get('startTime') else None
            end_time = int(query_params.get('endTime')) if query_params.get('endTime') else None
            
            result = list_insights(limit, last_key, sentiment_filter, start_time, end_time)
            return create_response(200, result)
        
        else:
            return create_response(405, {
                'error': 'Method not allowed'
            })
        
    except Exception as e:
        print(f"Error in insights API: {str(e)}")
        return create_response(500, {
            'error': 'Internal server error',
            'message': str(e)
        })

