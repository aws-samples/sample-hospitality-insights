"""
Lambda function for user role assignment (admin only).
Handles changing user roles and group memberships.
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
    Assign or change user role (admin only operation).
    
    Expected input:
    {
        "email": "user@example.com",
        "role": "Admin"  # or "RegularUser"
    }
    """
    # Check admin authorization
    auth_error = require_admin(event)
    if auth_error:
        return auth_error
    
    try:
        body = json.loads(event.get('body', '{}'))
        
        email = body.get('email')
        new_role = body.get('role')
        
        # Validate inputs
        if not email or not new_role:
            return create_error_response(400, 'Bad Request', 'Email and role are required')
        
        # Validate role
        if new_role not in ['Admin', 'RegularUser']:
            return create_error_response(400, 'Bad Request', 'Invalid role. Must be Admin or RegularUser')
        
        # Get current user groups
        groups_response = cognito.admin_list_groups_for_user(
            UserPoolId=USER_POOL_ID,
            Username=email
        )
        current_groups = [g['GroupName'] for g in groups_response.get('Groups', [])]
        
        # Remove user from all current groups
        for group in current_groups:
            cognito.admin_remove_user_from_group(
                UserPoolId=USER_POOL_ID,
                Username=email,
                GroupName=group
            )
        
        # Add user to new group
        cognito.admin_add_user_to_group(
            UserPoolId=USER_POOL_ID,
            Username=email,
            GroupName=new_role
        )
        
        # Update custom:role attribute
        cognito.admin_update_user_attributes(
            UserPoolId=USER_POOL_ID,
            Username=email,
            UserAttributes=[
                {'Name': 'custom:role', 'Value': new_role}
            ]
        )
        
        return create_response(200, {
            'message': 'Role assigned successfully',
            'username': email,
            'previousRole': current_groups[0] if current_groups else None,
            'newRole': new_role
        })
        
    except cognito.exceptions.UserNotFoundException:
        return create_error_response(404, 'Not Found', 'User not found')
    except Exception as e:
        print(f"Error assigning role: {str(e)}")
        return create_error_response(500, 'Internal Server Error')
