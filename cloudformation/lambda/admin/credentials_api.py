"""
Lambda function for managing API credentials (admin only).
Handles CRUD operations for credentials stored in AWS Secrets Manager.
All credential access is audit logged.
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

secretsmanager = boto3.client('secretsmanager')
cloudwatch = boto3.client('logs')

# Log group for audit logging
AUDIT_LOG_GROUP = os.environ.get('AUDIT_LOG_GROUP', '/aws/lambda/admin-audit')
AUDIT_LOG_STREAM = 'credential-access'


def audit_log(action: str, credential_id: str, user_email: str, details: Dict[str, Any] = None):
    """
    Log credential access to CloudWatch for audit trail.
    
    Args:
        action: Action performed (create, read, update, delete)
        credential_id: ID of the credential
        user_email: Email of the user performing the action
        details: Additional details to log
    """
    try:
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'action': action,
            'credentialId': credential_id,
            'userEmail': user_email,
            'details': details or {}
        }
        
        # Create log stream if it doesn't exist
        try:
            cloudwatch.create_log_stream(
                logGroupName=AUDIT_LOG_GROUP,
                logStreamName=AUDIT_LOG_STREAM
            )
        except cloudwatch.exceptions.ResourceAlreadyExistsException:
            pass
        
        # Put log event
        cloudwatch.put_log_events(
            logGroupName=AUDIT_LOG_GROUP,
            logStreamName=AUDIT_LOG_STREAM,
            logEvents=[{
                'timestamp': int(datetime.utcnow().timestamp() * 1000),
                'message': json.dumps(log_entry)
            }]
        )
    
    except Exception as e:
        # Don't fail the operation if audit logging fails, but log the error
        print(f'Failed to write audit log: {str(e)}')


def mask_credential(credential_value: str) -> str:
    """
    Mask credential value for safe display.
    Shows only first 4 and last 4 characters.
    
    Args:
        credential_value: The credential to mask
    
    Returns:
        Masked credential string
    """
    if not credential_value or len(credential_value) < 8:
        return '****'
    
    return f'{credential_value[:4]}...{credential_value[-4:]}'


def validate_credential(credential_data: Dict[str, Any]) -> Optional[str]:
    """
    Validate credential data.
    
    Returns:
        Error message if validation fails, None if valid
    """
    if 'platform' not in credential_data:
        return 'platform is required'
    
    if 'credentialType' not in credential_data:
        return 'credentialType is required (e.g., oauth_token, api_key, bearer_token)'
    
    if 'credentialValue' not in credential_data:
        return 'credentialValue is required'
    
    return None


def get_user_from_context(event: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract user information from request context.
    
    Args:
        event: Lambda event object
    
    Returns:
        Dictionary with user information (email, username, etc.)
    """
    # Try to get from authorizer context
    request_context = event.get('requestContext', {})
    authorizer = request_context.get('authorizer', {})
    
    # Extract email from claims
    claims = authorizer.get('claims', {})
    email = claims.get('email', 'unknown')
    username = claims.get('cognito:username', 'unknown')
    
    return {
        'email': email,
        'username': username
    }


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Handle credential CRUD operations.
    
    Supported operations:
    - GET /api/admin/credentials - List all credentials (masked)
    - GET /api/admin/credentials/{credentialId} - Get specific credential (masked)
    - POST /api/admin/credentials - Create new credential
    - PUT /api/admin/credentials/{credentialId} - Update credential
    - DELETE /api/admin/credentials/{credentialId} - Delete credential
    """
    
    # Get user info for audit logging
    user = get_user_from_context(event)
    user_email = user.get('email', 'unknown')

    http_method = event.get('httpMethod', '')
    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)
    if auth_error:
        return auth_error
    path_parameters = event.get('pathParameters') or {}
    credential_id = path_parameters.get('credentialId')
    
    try:
        if http_method == 'GET':
            if credential_id:
                return get_credential(credential_id, user_email)
            else:
                return list_credentials(user_email)
        
        elif http_method == 'POST':
            body = json.loads(event.get('body', '{}'))
            return create_credential(body, user_email)
        
        elif http_method == 'PUT':
            if not credential_id:
                return create_error_response(400, 'BadRequest', 'credentialId is required')
            body = json.loads(event.get('body', '{}'))
            return update_credential(credential_id, body, user_email)
        
        elif http_method == 'DELETE':
            if not credential_id:
                return create_error_response(400, 'BadRequest', 'credentialId is required')
            return delete_credential(credential_id, user_email)
        
        else:
            return create_error_response(405, 'MethodNotAllowed', f'Method {http_method} not allowed')
    
    except json.JSONDecodeError:
        return create_error_response(400, 'BadRequest', 'Invalid JSON in request body')
    except Exception as e:
        # CRITICAL: Never log credential values
        print(f'Error processing request: {type(e).__name__}')
        return create_error_response(500, 'InternalServerError', 'An error occurred processing the request')


def list_credentials(user_email: str) -> Dict[str, Any]:
    """List all credentials with masked values."""
    try:
        # List all secrets with our naming convention
        response = secretsmanager.list_secrets(
            Filters=[
                {'Key': 'tag-key', 'Values': [f"{os.environ.get('PROJECT_NAME', 'hospitality-insights')}-credential"]}
            ]
        )
        
        credentials = []
        for secret in response.get('SecretList', []):
            secret_id = secret['Name']
            
            # Convert tags list to dictionary
            tags = {tag['Key']: tag['Value'] for tag in secret.get('Tags', [])}
            
            # Get secret metadata (not the actual value)
            credentials.append({
                'credentialId': secret_id,
                'platform': tags.get('platform', 'unknown'),
                'credentialType': tags.get('credentialType', 'unknown'),
                'credentialValue': '****',  # Always masked in list view
                'createdAt': int(secret['CreatedDate'].timestamp() * 1000) if 'CreatedDate' in secret else None,
                'updatedAt': int(secret['LastChangedDate'].timestamp() * 1000) if 'LastChangedDate' in secret else None
            })
        
        # Audit log
        audit_log('list', 'all', user_email, {'count': len(credentials)})
        
        return create_response(200, {
            'credentials': credentials,
            'count': len(credentials)
        })
    
    except ClientError as e:
        print(f'Secrets Manager error: {type(e).__name__}')
        return create_error_response(500, 'SecretsManagerError', 'Failed to retrieve credentials')


def get_credential(credential_id: str, user_email: str) -> Dict[str, Any]:
    """Get a specific credential (masked)."""
    try:
        # Get secret metadata
        response = secretsmanager.describe_secret(SecretId=credential_id)
        
        # Get tags for platform and type
        tags = {tag['Key']: tag['Value'] for tag in response.get('Tags', [])}
        
        credential = {
            'credentialId': credential_id,
            'platform': tags.get('platform', 'unknown'),
            'credentialType': tags.get('credentialType', 'unknown'),
            'credentialValue': '****',  # Always masked
            'createdAt': int(response['CreatedDate'].timestamp() * 1000) if 'CreatedDate' in response else None,
            'updatedAt': int(response['LastChangedDate'].timestamp() * 1000) if 'LastChangedDate' in response else None
        }
        
        # Audit log
        audit_log('read', credential_id, user_email)
        
        return create_response(200, credential)
    
    except secretsmanager.exceptions.ResourceNotFoundException:
        return create_error_response(404, 'NotFound', f'Credential {credential_id} not found')
    except ClientError as e:
        print(f'Secrets Manager error: {type(e).__name__}')
        return create_error_response(500, 'SecretsManagerError', 'Failed to retrieve credential')


def create_credential(credential_data: Dict[str, Any], user_email: str) -> Dict[str, Any]:
    """Create a new credential in Secrets Manager."""
    # Validate input
    validation_error = validate_credential(credential_data)
    if validation_error:
        return create_error_response(400, 'ValidationError', validation_error)
    
    # Get environment from env var
    environment = os.environ.get('ENVIRONMENT', 'prod')
    project_name = os.environ.get('PROJECT_NAME', 'hospitality-insights')
    
    # Generate credential ID with proper naming pattern to match IAM policy
    credential_id = f"{project_name}/{environment}/{credential_data['platform']}-{str(uuid.uuid4())}"
    
    try:
        # Create secret
        secretsmanager.create_secret(
            Name=credential_id,
            Description=f"Credential for {credential_data['platform']} - {credential_data['credentialType']}",
            SecretString=credential_data['credentialValue'],
            Tags=[
                {'Key': f"{project_name}-credential", 'Value': 'true'},
                {'Key': 'platform', 'Value': credential_data['platform']},
                {'Key': 'credentialType', 'Value': credential_data['credentialType']},
                {'Key': 'createdBy', 'Value': user_email},
                {'Key': 'Project', 'Value': project_name}
            ]
        )
        
        # Audit log (never log the actual credential value)
        audit_log('create', credential_id, user_email, {
            'platform': credential_data['platform'],
            'credentialType': credential_data['credentialType']
        })
        
        # Return masked credential
        return create_response(201, {
            'credentialId': credential_id,
            'platform': credential_data['platform'],
            'credentialType': credential_data['credentialType'],
            'credentialValue': '****',  # Always masked
            'createdAt': int(datetime.utcnow().timestamp() * 1000)
        })
    
    except ClientError as e:
        print(f'Secrets Manager error: {type(e).__name__}')
        return create_error_response(500, 'SecretsManagerError', 'Failed to create credential')


def update_credential(credential_id: str, credential_data: Dict[str, Any], user_email: str) -> Dict[str, Any]:
    """Update an existing credential."""
    try:
        # Check if secret exists
        secretsmanager.describe_secret(SecretId=credential_id)
        
        # Update secret value if provided
        if 'credentialValue' in credential_data:
            secretsmanager.put_secret_value(
                SecretId=credential_id,
                SecretString=credential_data['credentialValue']
            )
        
        # Update tags if platform or type changed
        if 'platform' in credential_data or 'credentialType' in credential_data:
            # Get existing tags
            response = secretsmanager.describe_secret(SecretId=credential_id)
            existing_tags = {tag['Key']: tag['Value'] for tag in response.get('Tags', [])}
            
            # Update tags
            if 'platform' in credential_data:
                existing_tags['platform'] = credential_data['platform']
            if 'credentialType' in credential_data:
                existing_tags['credentialType'] = credential_data['credentialType']
            
            # Convert back to tag format
            new_tags = [{'Key': k, 'Value': v} for k, v in existing_tags.items()]
            
            # Remove old tags and add new ones
            secretsmanager.tag_resource(
                SecretId=credential_id,
                Tags=new_tags
            )
        
        # Audit log
        audit_log('update', credential_id, user_email, {
            'platform': credential_data.get('platform'),
            'credentialType': credential_data.get('credentialType')
        })
        
        # Get updated secret metadata
        response = secretsmanager.describe_secret(SecretId=credential_id)
        tags = {tag['Key']: tag['Value'] for tag in response.get('Tags', [])}
        
        return create_response(200, {
            'credentialId': credential_id,
            'platform': tags.get('platform', 'unknown'),
            'credentialType': tags.get('credentialType', 'unknown'),
            'credentialValue': '****',  # Always masked
            'updatedAt': int(response['LastChangedDate'].timestamp() * 1000) if 'LastChangedDate' in response else None
        })
    
    except secretsmanager.exceptions.ResourceNotFoundException:
        return create_error_response(404, 'NotFound', f'Credential {credential_id} not found')
    except ClientError as e:
        print(f'Secrets Manager error: {type(e).__name__}')
        return create_error_response(500, 'SecretsManagerError', 'Failed to update credential')


def delete_credential(credential_id: str, user_email: str) -> Dict[str, Any]:
    """Delete a credential from Secrets Manager."""
    try:
        # Check if secret exists
        secretsmanager.describe_secret(SecretId=credential_id)
        
        # Delete the secret (with recovery window)
        secretsmanager.delete_secret(
            SecretId=credential_id,
            RecoveryWindowInDays=7  # Allow recovery for 7 days
        )
        
        # Audit log
        audit_log('delete', credential_id, user_email)
        
        return create_response(200, {
            'message': 'Credential deleted successfully (recoverable for 7 days)',
            'credentialId': credential_id
        })
    
    except secretsmanager.exceptions.ResourceNotFoundException:
        return create_error_response(404, 'NotFound', f'Credential {credential_id} not found')
    except ClientError as e:
        print(f'Secrets Manager error: {type(e).__name__}')
        return create_error_response(500, 'SecretsManagerError', 'Failed to delete credential')
