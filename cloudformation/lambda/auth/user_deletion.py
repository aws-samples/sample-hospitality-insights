"""
Lambda function for user deletion (admin only).
Handles permanent deletion of user accounts.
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
    Delete a user from Cognito User Pool (admin only operation).
    
    Expected input:
    {
        "email": "user@example.com"
    }
    """
    # Check admin authorization
    auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        body = json.loads(event.get('body', '{}'))
        
        email = body.get('email')
        
        # Validate input
        if not email:
            return create_error_response(400, 'Bad Request', 'Email is required')
        
        # Delete user from Cognito
        cognito.admin_delete_user(
            UserPoolId=USER_POOL_ID,
            Username=email
        )
        
        return create_response(200, {
            'message': 'User deleted successfully',
            'username': email
        })
        
    except cognito.exceptions.UserNotFoundException:
        return create_error_response(404, 'Not Found', 'User not found')
    except Exception as e:
        print(f"Error deleting user: {str(e)}")
        return create_error_response(500, 'Internal Server Error')
