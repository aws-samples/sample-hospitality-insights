"""
SSO Config API
Returns the identity provider and Cognito domain for the frontend login page.
Unauthenticated — only exposes non-sensitive, publicly visible information.
"""
import json
import os

import boto3

cognito = boto3.client('cognito-idp')

_cache = {}


def lambda_handler(event, context):
    try:
        config = _get_sso_config()
        return _response(200, config)
    except Exception as e:
        print(f"sso_config error: {e}")
        return _response(200, {'provider': None, 'cognitoDomain': None})


def _get_sso_config():
    if _cache.get('config'):
        return _cache['config']

    user_pool_id = os.environ['USER_POOL_ID']
    client_id = os.environ['USER_POOL_CLIENT_ID']

    # Get identity providers on the app client
    client = cognito.describe_user_pool_client(
        UserPoolId=user_pool_id,
        ClientId=client_id,
    )['UserPoolClient']

    providers = client.get('SupportedIdentityProviders', [])
    # Filter out COGNITO — we only want federated providers
    federated = [p for p in providers if p != 'COGNITO']

    # Get the Cognito domain
    pool = cognito.describe_user_pool(UserPoolId=user_pool_id)['UserPool']
    domain = pool.get('Domain', '')

    config = {
        'provider': federated[0] if federated else None,
        'cognitoDomain': domain or None,
    }

    _cache['config'] = config
    return config


def _response(status, body):
    return {
        'statusCode': status,
        'headers': {
            'Content-Type': 'application/json',
            'Access-Control-Allow-Origin': '*',
            'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        },
        'body': json.dumps(body),
    }
