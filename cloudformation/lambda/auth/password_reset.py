"""
Lambda function for password reset.
Handles password reset requests and confirmations.
"""
import json
import boto3
import os
from typing import Dict, Any
from auth_utils import require_admin, create_response, create_error_response

cognito = boto3.client('cognito-idp')

USER_POOL_ID = os.environ['USER_POOL_ID']


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Reset user password (admin operation).
    
    Expected input:
    {
        "email": "user@example.com",
        "newPassword": "NewSecurePassword123!"
    }
    """
    # Check admin authorization
    auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        body = json.loads(event.get('body', '{}'))
        
        email = body.get('email')
        new_password = body.get('newPassword')
        
        # Validate inputs
        if not email or not new_password:
            return create_error_response(400, 'Bad Request', 'Email and new password are required')
        
        # Set new password (admin operation)
        cognito.admin_set_user_password(
            UserPoolId=USER_POOL_ID,
            Username=email,
            Password=new_password,
            Permanent=True
        )
        
        return create_response(200, {
            'message': 'Password reset successfully',
            'username': email
        })
        
    except cognito.exceptions.UserNotFoundException:
        return create_error_response(404, 'Not Found', 'User not found')
    except cognito.exceptions.InvalidPasswordException as e:
        return create_error_response(400, 'Bad Request', f'Invalid password: {str(e)}')
    except Exception as e:
        print(f"Error resetting password: {str(e)}")
        return create_error_response(500, 'Internal Server Error')
