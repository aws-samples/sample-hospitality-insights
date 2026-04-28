"""
Brands API Lambda
Handles CRUD operations for brands
"""
import json
import boto3
import os
from datetime import datetime
from uuid import uuid4
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser

dynamodb = boto3.resource('dynamodb')
brands_table = dynamodb.Table(os.environ['BRANDS_TABLE'])

def lambda_handler(event, context):
    """Handle Brands API requests"""
    try:
        http_method = event.get('httpMethod', '')
        if http_method == 'GET':
            auth_error = require_admin_or_poweruser(event)
        else:
            auth_error = require_admin(event)
        if auth_error:
            return auth_error
        path = event.get('path', '')
        
        if http_method == 'GET' and path == '/admin/brands':
            return list_brands(event)
        elif http_method == 'POST' and path == '/admin/brands':
            return create_brand(event)
        elif http_method == 'PUT' and '/admin/brands/' in path:
            return update_brand(event)
        elif http_method == 'DELETE' and '/admin/brands/' in path:
            return delete_brand(event)
        elif http_method == 'GET' and '/admin/brands/' in path:
            return get_brand(event)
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

def list_brands(event):
    """List all brands"""
    try:
        response = brands_table.scan()
        brands = response.get('Items', [])
        
        # Sort by name
        brands.sort(key=lambda x: x.get('name', '').lower())
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'brands': brands,
                'count': len(brands)
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error listing brands: {str(e)}")
        raise

def create_brand(event):
    """Create a new brand"""
    try:
        body = json.loads(event.get('body', '{}'))
        
        # Validate required fields
        if 'name' not in body:
            return {
                'statusCode': 400,
                'headers': cors_headers(),
                'body': json.dumps({'error': 'Missing required field: name'})
            }
        
        brand_id = str(uuid4())
        now = int(datetime.now().timestamp() * 1000)
        
        brand = {
            'brandId': brand_id,
            'name': body['name'],
            'description': body.get('description', ''),
            'createdAt': now,
            'updatedAt': now
        }
        
        brands_table.put_item(Item=brand)
        
        return {
            'statusCode': 201,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Brand created successfully',
                'brand': brand
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error creating brand: {str(e)}")
        raise

def update_brand(event):
    """Update an existing brand"""
    try:
        brand_id = event['path'].split('/')[-1]
        body = json.loads(event.get('body', '{}'))
        
        # Build update expression
        update_expr = 'SET updatedAt = :updatedAt'
        expr_values = {':updatedAt': int(datetime.now().timestamp() * 1000)}
        
        if 'name' in body:
            update_expr += ', #name = :name'
            expr_values[':name'] = body['name']
        
        if 'description' in body:
            update_expr += ', description = :description'
            expr_values[':description'] = body['description']
        
        response = brands_table.update_item(
            Key={'brandId': brand_id},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={'#name': 'name'},
            ExpressionAttributeValues=expr_values,
            ReturnValues='ALL_NEW'
        )
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({
                'message': 'Brand updated successfully',
                'brand': response['Attributes']
            }, default=str)
        }
    
    except Exception as e:
        print(f"Error updating brand: {str(e)}")
        raise

def delete_brand(event):
    """Delete a brand"""
    try:
        brand_id = event['path'].split('/')[-1]
        
        brands_table.delete_item(Key={'brandId': brand_id})
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps({'message': 'Brand deleted successfully'})
        }
    
    except Exception as e:
        print(f"Error deleting brand: {str(e)}")
        raise

def get_brand(event):
    """Get a single brand by ID"""
    try:
        brand_id = event['path'].split('/')[-1]
        
        response = brands_table.get_item(Key={'brandId': brand_id})
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'headers': cors_headers(),
                'body': json.dumps({'error': 'Brand not found'})
            }
        
        return {
            'statusCode': 200,
            'headers': cors_headers(),
            'body': json.dumps(response['Item'], default=str)
        }
    
    except Exception as e:
        print(f"Error getting brand: {str(e)}")
        raise

def cors_headers():
    """Return CORS headers"""
    return {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
    }
