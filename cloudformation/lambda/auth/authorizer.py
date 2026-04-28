"""
Lambda function for API Gateway JWT authorizer.
Validates JWT tokens and extracts user identity and role.
"""
import json
import os
import jwt
import requests
from typing import Dict, Any

USER_POOL_ID = os.environ['USER_POOL_ID']
REGION = os.environ.get('AWS_REGION', 'us-east-1')
CLIENT_ID = os.environ['CLIENT_ID']

# Cache for JWKS keys
_jwks_cache = None


def get_jwks():
    """Fetch and cache JWKS keys from Cognito."""
    global _jwks_cache
    if _jwks_cache is None:
        jwks_url = f'https://cognito-idp.{REGION}.amazonaws.com/{USER_POOL_ID}/.well-known/jwks.json'
        response = requests.get(jwks_url)
        _jwks_cache = response.json()
    return _jwks_cache


def verify_token(token: str) -> Dict[str, Any]:
    """Verify JWT token and return decoded payload."""
    # Get JWKS
    jwks = get_jwks()
    
    # Decode header to get kid
    unverified_header = jwt.get_unverified_header(token)
    kid = unverified_header['kid']
    
    # Find the correct key
    key = None
    for jwk_key in jwks['keys']:
        if jwk_key['kid'] == kid:
            key = jwt.algorithms.RSAAlgorithm.from_jwk(json.dumps(jwk_key))
            break
    
    if not key:
        raise ValueError('Public key not found')
    
    # Verify and decode token
    payload = jwt.decode(
        token,
        key,
        algorithms=['RS256'],
        audience=CLIENT_ID,
        options={'verify_exp': True}
    )
    
    return payload


def generate_policy(principal_id: str, effect: str, resource: str, context: Dict[str, Any] = None) -> Dict[str, Any]:
    """Generate IAM policy for API Gateway."""
    policy = {
        'principalId': principal_id,
        'policyDocument': {
            'Version': '2012-10-17',
            'Statement': [
                {
                    'Action': 'execute-api:Invoke',
                    'Effect': effect,
                    'Resource': resource
                }
            ]
        }
    }
    
    if context:
        policy['context'] = context
    
    return policy


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Authorize API Gateway requests using JWT tokens.
    
    Extracts token from Authorization header, validates it,
    and returns IAM policy with user context.
    """
    try:
        # Extract token from Authorization header
        token = event['authorizationToken']
        
        # Remove 'Bearer ' prefix if present
        if token.startswith('Bearer '):
            token = token[7:]
        
        # Verify token
        payload = verify_token(token)
        
        # Extract user information
        email = payload.get('email', payload.get('username', 'unknown'))
        
        # Extract role from custom claims or cognito:groups
        role = 'RegularUser'  # Default
        
        # Check custom:role claim
        if 'custom:role' in payload:
            role = payload['custom:role']
        # Check cognito:groups claim
        elif 'cognito:groups' in payload:
            groups = payload['cognito:groups']
            if 'Admin' in groups:
                role = 'Admin'
            elif 'RegularUser' in groups:
                role = 'RegularUser'
        
        # Generate allow policy with user context
        return generate_policy(
            principal_id=email,
            effect='Allow',
            resource=event['methodArn'],
            context={
                'email': email,
                'role': role,
                'sub': payload.get('sub', '')
            }
        )
        
    except jwt.ExpiredSignatureError:
        print("Token expired")
        raise Exception('Unauthorized')
    except jwt.InvalidTokenError as e:
        print(f"Invalid token: {str(e)}")
        raise Exception('Unauthorized')
    except Exception as e:
        print(f"Authorization error: {str(e)}")
        raise Exception('Unauthorized')
