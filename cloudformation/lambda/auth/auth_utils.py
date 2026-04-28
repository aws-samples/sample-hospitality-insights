"""
Shared utilities for authentication and authorization.
"""
import json
from typing import Dict, Any, Optional


def get_user_from_context(event: Dict[str, Any]) -> Dict[str, str]:
    """
    Extract user information from API Gateway authorizer context.
    
    Returns:
        Dict with 'email', 'role', and 'sub' keys
    """
    request_context = event.get('requestContext', {})
    authorizer = request_context.get('authorizer', {})
    
    return {
        'email': authorizer.get('email', ''),
        'role': authorizer.get('role', 'RegularUser'),
        'sub': authorizer.get('sub', '')
    }


def require_admin(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Check if the user has Admin role.
    
    Returns:
        None if user is admin, error response dict otherwise
    """
    user = get_user_from_context(event)
    
    if user['role'] != 'Admin':
        return {
            'statusCode': 403,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'error': 'Forbidden',
                'message': 'Admin role required for this operation'
            })
        }
    
    return None


def create_response(status_code: int, body: Dict[str, Any], headers: Dict[str, str] = None) -> Dict[str, Any]:
    """
    Create a standardized API Gateway response.
    
    Args:
        status_code: HTTP status code
        body: Response body as dict
        headers: Optional additional headers
    
    Returns:
        API Gateway response dict
    """
    default_headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': '*',
        'Access-Control-Allow-Methods': '*'
    }
    
    if headers:
        default_headers.update(headers)
    
    return {
        'statusCode': status_code,
        'headers': default_headers,
        'body': json.dumps(body)
    }


def create_error_response(status_code: int, error: str, message: str = None) -> Dict[str, Any]:
    """
    Create a standardized error response.
    
    Args:
        status_code: HTTP status code
        error: Error type/name
        message: Optional detailed error message
    
    Returns:
        API Gateway error response dict
    """
    body = {'error': error}
    if message:
        body['message'] = message
    
    return create_response(status_code, body)
