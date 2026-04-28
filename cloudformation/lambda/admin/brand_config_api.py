"""
Lambda function for managing brand configuration (admin only).
Handles GET/PUT operations for brand/company name, aliases, app title, and logo.
"""
import json
import os
import uuid
from datetime import datetime
from typing import Dict, Any, Optional
import boto3
from botocore.exceptions import ClientError
from auth_utils import create_response, create_error_response, require_admin, require_admin_or_poweruser
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
s3_client = boto3.client('s3')
brand_config_table = dynamodb.Table(os.environ.get('BRAND_CONFIG_TABLE', f"{os.environ.get('PROJECT_NAME', 'hospitality-insights')}-brand-config-{os.environ.get('ENVIRONMENT', 'dev')}"))

FRONTEND_BUCKET = os.environ.get('FRONTEND_BUCKET', '')
CONFIG_ID = 'default'
LOGO_PREFIX = 'logos/'
PRESIGNED_URL_EXPIRY = 300  # 5 minutes


def decimal_to_number(obj):
    if isinstance(obj, list):
        return [decimal_to_number(i) for i in obj]
    elif isinstance(obj, dict):
        return {k: decimal_to_number(v) for k, v in obj.items()}
    elif isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    return obj


def validate_brand_config(config_data: Dict[str, Any]) -> Optional[str]:
    if 'brandName' not in config_data:
        return 'brandName is required'
    if not config_data['brandName'].strip():
        return 'brandName cannot be empty'
    if 'companyName' in config_data and not config_data['companyName'].strip():
        return 'companyName cannot be empty if provided'
    if 'aliases' in config_data:
        if not isinstance(config_data['aliases'], list):
            return 'aliases must be an array'
        for alias in config_data['aliases']:
            if not isinstance(alias, str) or not alias.strip():
                return 'aliases must be non-empty strings'
    return None


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    http_method = event.get('httpMethod', '')
    path = event.get('path', '')

    if http_method != 'GET':
        auth_error = require_admin(event)
        if auth_error:
            return auth_error

    try:
        if http_method == 'GET':
            return get_brand_config()
        elif http_method == 'PUT':
            body = json.loads(event.get('body', '{}'))
            return update_brand_config(body)
        elif http_method == 'POST' and path.endswith('/logo-upload'):
            body = json.loads(event.get('body', '{}'))
            return get_logo_upload_url(body)
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        print(f'Error processing request: {str(e)}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def get_brand_config() -> Dict[str, Any]:
    try:
        response = brand_config_table.get_item(Key={'configId': CONFIG_ID})
        if 'Item' not in response:
            return create_response(200, {
                'configId': CONFIG_ID,
                'brandName': '',
                'companyName': '',
                'aliases': [],
                'appTitle': '',
                'logoUrl': '',
                'configured': False
            })
        config = response['Item']
        config['configured'] = True
        return create_response(200, decimal_to_number(config))
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to retrieve brand configuration')


def update_brand_config(config_data: Dict[str, Any]) -> Dict[str, Any]:
    validation_error = validate_brand_config(config_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)

    brand_name = config_data['brandName'].strip()
    company_name = config_data.get('companyName', '').strip()
    aliases = list(set(a.strip() for a in config_data.get('aliases', []) if a.strip()))
    app_title = config_data.get('appTitle', '').strip()
    logo_url = config_data.get('logoUrl', '').strip()

    timestamp = int(datetime.utcnow().timestamp() * 1000)

    try:
        response = brand_config_table.get_item(Key={'configId': CONFIG_ID})
        is_new = 'Item' not in response

        config_item = {
            'configId': CONFIG_ID,
            'brandName': brand_name,
            'companyName': company_name,
            'aliases': aliases,
            'appTitle': app_title,
            'logoUrl': logo_url,
            'updatedAt': timestamp,
            'createdAt': timestamp if is_new else response['Item'].get('createdAt', timestamp)
        }

        brand_config_table.put_item(Item=config_item)
        config_item['configured'] = True
        return create_response(200, decimal_to_number(config_item))
    except ClientError as e:
        print(f'DynamoDB error: {str(e)}')
        return create_error_response(500, 'DatabaseError', 'Failed to update brand configuration')


def get_logo_upload_url(body: Dict[str, Any]) -> Dict[str, Any]:
    if not FRONTEND_BUCKET:
        return create_error_response(500, 'ConfigError', 'FRONTEND_BUCKET not configured')

    content_type = body.get('contentType', 'image/png')
    allowed_types = ['image/png', 'image/jpeg', 'image/jpg', 'image/gif', 'image/svg+xml', 'image/webp']
    if content_type not in allowed_types:
        return create_error_response(400, 'ValidationError', f'Invalid content type. Allowed: {", ".join(allowed_types)}')

    image_data = body.get('imageData')
    if not image_data:
        return create_error_response(400, 'ValidationError', 'imageData is required')

    try:
        import base64
        image_bytes = base64.b64decode(image_data)
    except Exception:
        return create_error_response(400, 'ValidationError', 'imageData must be valid base64')

    # 2MB limit
    if len(image_bytes) > 2 * 1024 * 1024:
        return create_error_response(400, 'ValidationError', 'Image must be under 2MB')

    ext = content_type.split('/')[-1].replace('svg+xml', 'svg')
    key = f'{LOGO_PREFIX}{uuid.uuid4()}.{ext}'

    try:
        s3_client.put_object(
            Bucket=FRONTEND_BUCKET,
            Key=key,
            Body=image_bytes,
            ContentType=content_type,
        )
        return create_response(200, {'key': key})
    except ClientError as e:
        print(f'S3 error: {str(e)}')
        return create_error_response(500, 'S3Error', 'Failed to upload logo')
