"""
Utilities for Lambda functions.
"""
import json
import base64
from typing import Dict, Any, Optional


def get_user_groups(event: Dict[str, Any]) -> list:
    """Extract Cognito groups from the verified JWT claims in the request context."""
    try:
        claims = event.get('requestContext', {}).get('authorizer', {}).get('claims', {})
        groups_str = claims.get('cognito:groups', '')
        if not groups_str:
            return []
        # Cognito returns groups as a comma-separated string or a JSON-like list string
        if groups_str.startswith('['):
            import ast
            return ast.literal_eval(groups_str)
        return [g.strip() for g in groups_str.split(',')]
    except Exception:
        return []


def require_admin(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Returns a 403 error response if the caller is not in the Admin group.
    Returns None if the caller is authorized.
    Backend enforcement — do not rely on frontend for security.
    """
    groups = get_user_groups(event)
    if 'Admin' not in groups:
        return create_error_response(403, 'Forbidden: Admin access required')
    return None


def require_admin_or_poweruser(event: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Returns a 403 error response if the caller is not in Admin or PowerUser group.
    Use this for read-only endpoints that PowerUsers can access.
    Returns None if the caller is authorized.
    """
    groups = get_user_groups(event)
    if 'Admin' not in groups and 'PowerUser' not in groups:
        return create_error_response(403, 'Forbidden: Admin or PowerUser access required')
    return None


def create_response(status_code: int, body: Any, headers: Dict[str, str] = None) -> Dict[str, Any]:
    """Create a standardized API Gateway response."""
    default_headers = {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS'
    }
    
    if headers:
        default_headers.update(headers)
    
    return {
        'statusCode': status_code,
        'headers': default_headers,
        'body': json.dumps(body) if not isinstance(body, str) else body
    }


def create_error_response(status_code: int, message: str, error_type: str = None) -> Dict[str, Any]:
    """Create a standardized error response."""
    error_body = {
        'error': True,
        'message': message
    }
    
    if error_type:
        error_body['type'] = error_type
    
    return create_response(status_code, error_body)
