"""
Lambda function for user registration.
Handles new user sign-up with Cognito.
"""
import json
import boto3
import os
from typing import Dict, Any

cognito = boto3.client('cognito-idp')

USER_POOL_ID = os.environ['USER_POOL_ID']


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Register a new user in Cognito User Pool.
    
    Expected input:
    {
        "email": "user@example.com",
        "password": "SecurePassword123!",
        "role": "RegularUser"  # Optional, defaults to RegularUser
    }
    """
    try:
        body = json.loads(event.get('body', '{}'))
        
        email = body.get('email')
        password = body.get('password')
        role = body.get('role', 'RegularUser')
        
        # Validate inputs
        if not email or not password:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Email and password are required'})
            }
        
        # Validate role
        if role not in ['Admin', 'RegularUser']:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Invalid role. Must be Admin or RegularUser'})
            }
        
        # Create user in Cognito
        response = cognito.admin_create_user(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[
                {'Name': 'email', 'Value': email},
                {'Name': 'email_verified', 'Value': 'true'},
                {'Name': 'custom:role', 'Value': role}
            ],
            TemporaryPassword=password,
            MessageAction='SUPPRESS'  # Don't send welcome email
        )
        
        # Set permanent password
        cognito.admin_set_user_password(
            UserPoolId=USER_POOL_ID,
            Username=email,
            Password=password,
            Permanent=True
        )
        
        # Add user to appropriate group
        cognito.admin_add_user_to_group(
            UserPoolId=USER_POOL_ID,
            Username=email,
            GroupName=role
        )
        
        return {
            'statusCode': 201,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'message': 'User registered successfully',
                'username': email,
                'role': role
            })
        }
        
    except cognito.exceptions.UsernameExistsException:
        return {
            'statusCode': 409,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'User already exists'})
        }
    except cognito.exceptions.InvalidPasswordException as e:
        return {
            'statusCode': 400,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': f'Invalid password: {str(e)}'})
        }
    except Exception as e:
        print(f"Error registering user: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({'error': 'Internal server error'})
        }
