"""
Lambda function for user login.
Handles user authentication with Cognito.
"""
import json
import boto3
import os
from typing import Dict, Any

cognito = boto3.client('cognito-idp')

USER_POOL_ID = os.environ['USER_POOL_ID']
CLIENT_ID = os.environ['CLIENT_ID']


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Authenticate user and return JWT tokens.
    
    Expected input:
    {
        "email": "user@example.com",
        "password": "SecurePassword123!"
    }
    """
    try:
        body = json.loads(event.get('body', '{}'))
        
        email = body.get('email')
        password = body.get('password')
        
        # Validate inputs
        if not email or not password:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Email and password are required'})
            }
        
        # Authenticate with Cognito
        response = cognito.admin_initiate_auth(
            UserPoolId=USER_POOL_ID,
            ClientId=CLIENT_ID,
            AuthFlow='ADMIN_NO_SRP_AUTH',
            AuthParameters={
                'USERNAME': email,
                'PASSWORD': password
            }
        )
        
        # Get user attributes to include role
        user_info = cognito.admin_get_user(
            UserPoolId=USER_POOL_ID,
            Username=email
        )
        
        # Extract role from user attributes
        role = 'RegularUser'  # Default
        for attr in user_info.get('UserAttributes', []):
            if attr['Name'] == 'custom:role':
                role = attr['Value']
                break
        
        # Get user groups
        groups_response = cognito.admin_list_groups_for_user(
            UserPoolId=USER_POOL_ID,
            Username=email
        )
        groups = [g['GroupName'] for g in groups_response.get('Groups', [])]
        
        return {
            'statusCode': 200,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'message': 'Login successful',
                'tokens': {
                    'idToken': response['AuthenticationResult']['IdToken'],
                    'accessToken': response['AuthenticationResult']['AccessToken'],
                    'refreshToken': response['AuthenticationResult']['RefreshToken'],
                    'expiresIn': response['AuthenticationResult']['ExpiresIn']
                },
                'user': {
                    'email': email,
                    'role': role,
                    'groups': groups
                }
            })
        }
        
    except Exception as e:
        # Handle Cognito-specific errors
        if hasattr(e, 'response') and 'Error' in e.response:
            error_code = e.response['Error'].get('Code', '')
            
            if error_code in ['NotAuthorizedException', 'UserNotFoundException']:
                return {
                    'statusCode': 401,
                    'headers': {'Content-Type': 'application/json'},
                    'body': json.dumps({'error': 'Invalid email or password'})
                }
        
        # Generic error handling
        print(f"Error during login: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Internal server error'})
        }
