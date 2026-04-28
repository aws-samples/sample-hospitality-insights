"""
Lambda function for managing platform configurations (admin only).
Handles platform enable/disable, subreddit specification, and status monitoring.
"""
import json
import os
from datetime import datetime
from typing import Dict, Any
import boto3
from botocore.exceptions import ClientError

# Import auth utilities from parent directory
import sys
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser
from decimal import Decimal

_project = os.environ.get('PROJECT_NAME', 'hospitality-insights')
_env = os.environ.get('ENVIRONMENT', 'dev')

dynamodb = boto3.resource('dynamodb')
sources_table = dynamodb.Table(os.environ.get('SOURCES_TABLE', f'{_project}-sources-{_env}'))
raw_posts_table = dynamodb.Table(os.environ.get('RAW_POSTS_TABLE', f'{_project}-raw-posts-{_env}'))
scheduler = boto3.client('scheduler', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
stepfunctions = boto3.client('stepfunctions')

SCHEDULE_NAME = os.environ.get('SCRAPER_SCHEDULE_NAME', f'{_project}-scraper-schedule-{_env}')
SCRAPER_WORKFLOW_ARN = os.environ.get('SCRAPER_WORKFLOW_ARN', '')

def get_scraping_interval() -> str:
    """Fetch the actual scraping interval from EventBridge Scheduler."""
    try:
        response = scheduler.get_schedule(Name=SCHEDULE_NAME)
        expression = response.get('ScheduleExpression', '')
        # Convert "rate(X unit)" to a human-readable string
        if expression.startswith('rate('):
            inner = expression[5:-1]  # e.g. "1 hours" or "15 minutes"
            parts = inner.split()
            if len(parts) == 2:
                value, unit = parts
                unit = unit.rstrip('s')  # normalize plural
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


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle platform configuration operations.
    
    Supported operations:
    - GET /api/admin/platforms - Get all platform statuses and statistics
    - PUT /api/admin/platforms/{sourceId}/enable - Enable a platform
    - PUT /api/admin/platforms/{sourceId}/disable - Disable a platform
    - PUT /api/admin/platforms/{sourceId}/subreddit - Update Reddit subreddit
    """
    
    http_method = event.get('httpMethod', '')
    path_parameters = event.get('pathParameters') or {}
    source_id = path_parameters.get('sourceId')
    action = path_parameters.get('action')

    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        if http_method == 'GET':
            return get_platform_statuses()
        
        elif http_method == 'PUT':
            if not source_id:
                return create_error_response(400, 'BadRequest', 'sourceId is required')
            
            if action == 'enable':
                return enable_platform(source_id)
            elif action == 'disable':
                return disable_platform(source_id)
            elif action == 'subreddit':
                body = json.loads(event.get('body', '{}'))
                return update_subreddit(source_id, body)
            elif action == 'hashtag':
                body = json.loads(event.get('body', '{}'))
                return update_hashtag(source_id, body)
            else:
                return create_error_response(400, 'BadRequest', f'Invalid action: {action}')
        
        elif http_method == 'POST':
            if not SCRAPER_WORKFLOW_ARN:
                return create_error_response(500, 'InternalServerError', 'SCRAPER_WORKFLOW_ARN not configured')
            response = stepfunctions.start_execution(
                stateMachineArn=SCRAPER_WORKFLOW_ARN,
                input=json.dumps({'scrapingInterval': '15min', 'triggeredBy': 'manual'})
            )
            return create_response(200, {'executionArn': response['executionArn'], 'status': 'started'})
        
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        print(f'Error processing request: {str(e)}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def get_platform_statuses() -> Dict[str, Any]:
    """Get status and statistics for all platforms."""
    try:
        # Get all sources
        response = sources_table.scan()
        sources = response.get('Items', [])

        # Fetch real interval from EventBridge Scheduler once
        scraping_interval = get_scraping_interval()
        
        # Calculate statistics for each source
        platform_stats = []
        
        for source in sources:
            source_id = source['sourceId']
            platform = source.get('platform', 'tripadvisor')
            if not platform:
                platform = 'tripadvisor'
            
            # Get post count for this source (last 24 hours)
            now = int(datetime.utcnow().timestamp() * 1000)
            twenty_four_hours_ago = now - (24 * 60 * 60 * 1000)
            
            try:
                # Query posts for this source — timestampPostId format is "{timestamp}#{postId}"
                posts_response = raw_posts_table.query(
                    KeyConditionExpression='platformSourceId = :psi AND timestampPostId > :ts',
                    ExpressionAttributeValues={
                        ':psi': f"{platform}#{source_id}",
                        ':ts': f"{twenty_four_hours_ago}#"
                    },
                    Select='COUNT'
                )
                post_count_24h = posts_response.get('Count', 0)
                # Handle pagination for count
                while 'LastEvaluatedKey' in posts_response:
                    posts_response = raw_posts_table.query(
                        KeyConditionExpression='platformSourceId = :psi AND timestampPostId > :ts',
                        ExpressionAttributeValues={
                            ':psi': f"{platform}#{source_id}",
                            ':ts': f"{twenty_four_hours_ago}#"
                        },
                        Select='COUNT',
                        ExclusiveStartKey=posts_response['LastEvaluatedKey']
                    )
                    post_count_24h += posts_response.get('Count', 0)
            except Exception as e:
                print(f"Error counting posts for {source_id}: {e}")
                post_count_24h = 0
            
            # Build platform status
            platform_stat = {
                'sourceId': source_id,
                'platform': platform,
                'enabled': source.get('enabled', True),
                'status': source.get('status', 'unknown'),
                'type': source.get('type', 'unknown'),
                'scrapingInterval': scraping_interval,
                'lastScrapedAt': source.get('lastScrapedAt'),
                'postsLast24h': post_count_24h,
                'hasCredentials': 'credentialId' in source and source['credentialId']
            }
            
            # Add Reddit-specific info
            if platform == 'reddit':
                platform_stat['subreddit'] = source.get('subreddit', '')
            
            # Add Twitter-specific info
            if platform == 'twitter':
                platform_stat['hashtag'] = source.get('hashtag', '')
            
            platform_stats.append(platform_stat)
        
        # Sort by platform name
        platform_stats.sort(key=lambda x: x['platform'])
        
        return create_response(200, {
            'platforms': decimal_to_number(platform_stats),
            'count': len(platform_stats)
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve platform statuses')


def enable_platform(source_id: str) -> Dict[str, Any]:
    """Enable a platform source."""
    try:
        # Check if source exists
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        # Update enabled status
        timestamp = int(datetime.utcnow().timestamp() * 1000)
        response = sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET enabled = :enabled, updatedAt = :updatedAt, #status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':enabled': True,
                ':updatedAt': timestamp,
                ':status': 'active'
            },
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, {
            'message': 'Platform enabled successfully',
            'source': decimal_to_number(response['Attributes'])
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to enable platform')


def disable_platform(source_id: str) -> Dict[str, Any]:
    """Disable a platform source."""
    try:
        # Check if source exists
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        # Update enabled status
        timestamp = int(datetime.utcnow().timestamp() * 1000)
        response = sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET enabled = :enabled, updatedAt = :updatedAt, #status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={
                ':enabled': False,
                ':updatedAt': timestamp,
                ':status': 'paused'
            },
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, {
            'message': 'Platform disabled successfully',
            'source': decimal_to_number(response['Attributes'])
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to disable platform')


def update_subreddit(source_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Update subreddit for a Reddit source."""
    try:
        # Check if source exists and is Reddit
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        source = response['Item']
        if source.get('platform') != 'reddit':
            return create_error_response(400, 'BadRequest', 'Source is not a Reddit source')
        
        # Validate subreddit
        if 'subreddit' not in body:
            return create_error_response(400, 'ValidationError', 'subreddit is required')
        
        subreddit = body['subreddit'].strip()
        if not subreddit:
            return create_error_response(400, 'ValidationError', 'subreddit cannot be empty')
        
        # Remove r/ prefix if present
        if subreddit.startswith('r/'):
            subreddit = subreddit[2:]
        
        # Update subreddit
        timestamp = int(datetime.utcnow().timestamp() * 1000)
        response = sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET subreddit = :subreddit, updatedAt = :updatedAt',
            ExpressionAttributeValues={
                ':subreddit': subreddit,
                ':updatedAt': timestamp
            },
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, {
            'message': 'Subreddit updated successfully',
            'source': decimal_to_number(response['Attributes'])
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update subreddit')


def update_hashtag(source_id: str, body: Dict[str, Any]) -> Dict[str, Any]:
    """Update hashtag for a Twitter source."""
    try:
        # Check if source exists and is Twitter
        response = sources_table.get_item(Key={'sourceId': source_id})
        if 'Item' not in response:
            return create_error_response(404, 'NotFound', f'Source {source_id} not found')
        
        source = response['Item']
        if source.get('platform') != 'twitter':
            return create_error_response(400, 'BadRequest', 'Source is not a Twitter source')
        
        # Validate hashtag
        if 'hashtag' not in body:
            return create_error_response(400, 'ValidationError', 'hashtag is required')
        
        hashtag = body['hashtag'].strip()
        if not hashtag:
            return create_error_response(400, 'ValidationError', 'hashtag cannot be empty')
        
        # Remove # prefix if present
        if hashtag.startswith('#'):
            hashtag = hashtag[1:]
        
        # Update hashtag
        timestamp = int(datetime.utcnow().timestamp() * 1000)
        response = sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET hashtag = :hashtag, updatedAt = :updatedAt',
            ExpressionAttributeValues={
                ':hashtag': hashtag,
                ':updatedAt': timestamp
            },
            ReturnValues='ALL_NEW'
        )
        
        return create_response(200, {
            'message': 'Hashtag updated successfully',
            'source': decimal_to_number(response['Attributes'])
        })
    
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update hashtag')
