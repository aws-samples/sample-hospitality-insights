"""
People API Lambda
Handles CRUD operations for people
"""
import json
import boto3
import os
from datetime import datetime
from uuid import uuid4
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser

dynamodb = boto3.resource('dynamodb')
people_table = dynamodb.Table(os.environ['PEOPLE_TABLE'])

def lambda_handler(event, context):
    """Handle People API requests"""
    try:
        http_method = event.get('httpMethod', '')
        if http_method == 'GET':
            auth_error = require_admin_or_poweruser(event)
        else:
            auth_error = require_admin(event)
        if auth_error:
            return auth_error
        path = event.get('path', '')
        
        if http_method == 'GET' and path == '/admin/people':
            return list_people(event)
        elif http_method == 'POST' and path == '/admin/people':
            return create_person(event)
        elif http_method == 'PUT' and '/admin/people/' in path:
            return update_person(event)
        elif http_method == 'DELETE' and '/admin/people/' in path:
            return delete_person(event)
        elif http_method == 'GET' and '/admin/people/' in path:
            return get_person(event)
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

def list_people(event):
    """List all people with optional brand filtering"""
    query_params = event.get('queryStringParameters') or {}
    brand_filter = query_params.get('brandId')
    
    try:
        if brand_filter:
            # Query by brandId using GSI
            response = people_table.query(
                IndexName='brandId-index',
                KeyConditionExpression='brandId = :brandId',
                ExpressionAttributeValues={':brandId': brand_filter}
            )
        else:
            # Scan all people
            response = people_table.scan()
        
        people = response.get('Items', [])
        
        # Sort by name
        people.sort(key=lambda x: x.get('name', '').lower())
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'people': people,
                'count': len(people)
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error listing people: {str(e)}")
        raise

def create_person(event):
    """Create a new person"""
    try:
        body = json.loads(event.get('body', '{}'))
        
        # Validate required fields
        required_fields = ['name', 'brandId']
        for field in required_fields:
            if field not in body:
                return {
                    'statusCode': 400,
                    'headers': cors_headers(),
                    'body': json.dumps({'error': f'Missing required field: {field}'})
                }
        
        person_id = str(uuid4())
        now = int(datetime.now().timestamp() * 1000)
        
        person = {
            'personId': person_id,
            'name': body['name'],
            'email': body.get('email', ''),
            'role': body.get('role', ''),
            'brandId': body['brandId'],
            'createdAt': now,
            'updatedAt': now
        }
        
        people_table.put_item(Item=person)
        
        return {
            'statusCode': 201,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Person created successfully',
                'person': person
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error creating person: {str(e)}")
        raise

def update_person(event):
    """Update an existing person"""
    try:
        person_id = event['path'].split('/')[-1]
        body = json.loads(event.get('body', '{}'))
        
        # Build update expression
        update_expr = 'SET updatedAt = :updatedAt'
        expr_values = {':updatedAt': int(datetime.now().timestamp() * 1000)}
        expr_names = {}
        
        if 'name' in body:
            update_expr += ', #name = :name'
            expr_names['#name'] = 'name'
            expr_values[':name'] = body['name']
        
        if 'email' in body:
            update_expr += ', email = :email'
            expr_values[':email'] = body['email']
        
        if 'role' in body:
            update_expr += ', #role = :role'
            expr_names['#role'] = 'role'
            expr_values[':role'] = body['role']
        
        if 'brandId' in body:
            update_expr += ', brandId = :brandId'
            expr_values[':brandId'] = body['brandId']
        
        update_params = {
            'Key': {'personId': person_id},
            'UpdateExpression': update_expr,
            'ExpressionAttributeValues': expr_values,
            'ReturnValues': 'ALL_NEW'
        }
        
        if expr_names:
            update_params['ExpressionAttributeNames'] = expr_names
        
        response = people_table.update_item(**update_params)
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Person updated successfully',
                'person': response['Attributes']
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error updating person: {str(e)}")
        raise

def delete_person(event):
    """Delete a person"""
    try:
        person_id = event['path'].split('/')[-1]
        
        people_table.delete_item(Key={'personId': person_id})
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({'message': 'Person deleted successfully'})
        }
    
    except Exception as e:
        print(f"Error deleting person: {str(e)}")
        raise

def get_person(event):
    """Get a single person by ID"""
    try:
        person_id = event['path'].split('/')[-1]
        
        response = people_table.get_item(Key={'personId': person_id})
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'headers': cors_headers(),
                'body': json.dumps({'error': 'Person not found'})
            }
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps(response['Item'], default=str)
        }
    
    except Exception as e:
        print(f"Error getting person: {str(e)}")
        raise

def cors_headers():
    """Return CORS headers"""
    return {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
    }
