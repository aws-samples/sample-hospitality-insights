"""
Actions API Lambda
Handles CRUD operations for action items
"""
import json
import boto3
import os
from datetime import datetime
from uuid import uuid4

dynamodb = boto3.resource('dynamodb')
actions_table = dynamodb.Table(os.environ['ACTIONS_TABLE'])

def lambda_handler(event, context):
    """Handle Actions API requests"""
    try:
        http_method = event.get('httpMethod', '')
        path = event.get('path', '')
        
        if http_method == 'GET' and path == '/actions':
            return list_actions(event)
        elif http_method == 'POST' and path == '/actions':
            return create_action(event)
        elif http_method == 'PUT' and '/actions/' in path:
            return update_action(event)
        elif http_method == 'DELETE' and '/actions/' in path:
            return delete_action(event)
        elif http_method == 'GET' and '/actions/' in path:
            return get_action(event)
        else:
            return {
                'statusCode': 404,
                'headers': cors_headers(),
                'body': json.dumps({'error': 'Not found'})
            }
    
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': cors_headers(),
            'body': json.dumps({'error': str(e)})
        }

def list_actions(event):
    """List all actions with optional filtering"""
    query_params = event.get('queryStringParameters') or {}
    status_filter = query_params.get('status')
    limit = int(query_params.get('limit', '50'))
    
    try:
        if status_filter:
            # Query by status
            response = actions_table.query(
                IndexName='status-dueDate-index',
                KeyConditionExpression='#status = :status',
                ExpressionAttributeNames={'#status': 'status'},
                ExpressionAttributeValues={':status': status_filter},
                Limit=limit,
                ScanIndexForward=True  # Sort by dueDate ascending
            )
        else:
            # Scan all actions
            response = actions_table.scan(Limit=limit)
        
        actions = response.get('Items', [])
        
        # Sort by dueDate
        actions.sort(key=lambda x: x.get('dueDate', 0))
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'actions': actions,
                'count': len(actions)
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error listing actions: {str(e)}")
        raise

def create_action(event):
    """Create a new action"""
    try:
        body = json.loads(event.get('body', '{}'))
        
        # Validate required fields
        required_fields = ['title', 'dueDate', 'insightPostId']
        for field in required_fields:
            if field not in body:
                return {
                    'statusCode': 400,
                    'headers': cors_headers(),
                    'body': json.dumps({'error': f'Missing required field: {field}'})
                }
        
        action_id = str(uuid4())
        now = int(datetime.now().timestamp() * 1000)
        
        action = {
            'actionId': action_id,
            'title': body['title'],
            'description': body.get('description', ''),
            'assignedTo': body.get('assignedTo', ''),
            'dueDate': int(body['dueDate']),
            'status': 'pending',
            'insightPostId': body['insightPostId'],
            'insightTopic': body.get('insightTopic', ''),
            'notes': body.get('notes', []),
            'createdAt': now,
            'updatedAt': now
        }
        
        actions_table.put_item(Item=action)
        
        return {
            'statusCode': 201,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Action created successfully',
                'action': action
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error creating action: {str(e)}")
        raise

def update_action(event):
    """Update an existing action"""
    try:
        action_id = event['path'].split('/')[-1]
        body = json.loads(event.get('body', '{}'))
        
        # Build update expression
        update_expr = 'SET updatedAt = :updatedAt'
        expr_values = {':updatedAt': int(datetime.now().timestamp() * 1000)}
        expr_names = {}
        
        if 'title' in body:
            update_expr += ', title = :title'
            expr_values[':title'] = body['title']
        
        if 'description' in body:
            update_expr += ', description = :description'
            expr_values[':description'] = body['description']
        
        if 'assignedTo' in body:
            update_expr += ', assignedTo = :assignedTo'
            expr_values[':assignedTo'] = body['assignedTo']
        
        if 'dueDate' in body:
            update_expr += ', dueDate = :dueDate'
            expr_values[':dueDate'] = int(body['dueDate'])
        
        if 'status' in body:
            update_expr += ', #status = :status'
            expr_names['#status'] = 'status'
            expr_values[':status'] = body['status']
            
            # If marking as completed, add completedAt
            if body['status'] == 'completed':
                update_expr += ', completedAt = :completedAt'
                expr_values[':completedAt'] = int(datetime.now().timestamp() * 1000)
        
        if 'notes' in body:
            update_expr += ', notes = :notes'
            expr_values[':notes'] = body['notes']
        
        update_params = {
            'Key': {'actionId': action_id},
            'UpdateExpression': update_expr,
            'ExpressionAttributeValues': expr_values,
            'ReturnValues': 'ALL_NEW'
        }
        
        if expr_names:
            update_params['ExpressionAttributeNames'] = expr_names
        
        response = actions_table.update_item(**update_params)
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Action updated successfully',
                'action': response['Attributes']
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error updating action: {str(e)}")
        raise

def delete_action(event):
    """Delete an action"""
    try:
        action_id = event['path'].split('/')[-1]
        
        actions_table.delete_item(Key={'actionId': action_id})
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({'message': 'Action deleted successfully'})
        }
    
    except Exception as e:
        print(f"Error deleting action: {str(e)}")
        raise

def get_action(event):
    """Get a single action by ID"""
    try:
        action_id = event['path'].split('/')[-1]
        
        response = actions_table.get_item(Key={'actionId': action_id})
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'headers': cors_headers(),
                'body': json.dumps({'error': 'Action not found'})
            }
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps(response['Item'], default=str)
        }
    
    except Exception as e:
        print(f"Error getting action: {str(e)}")
        raise

def cors_headers():
    """Return CORS headers"""
    return {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
    }
