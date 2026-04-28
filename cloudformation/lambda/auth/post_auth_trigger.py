"""
Post Authentication Trigger
Stamps custom:last_login on every successful Cognito sign-in.
Must never raise — a failure here would block the user's login.
"""
import boto3
from datetime import datetime, timezone

cognito = boto3.client('cognito-idp')


def lambda_handler(event, context):
    try:
        cognito.admin_update_user_attributes(
            UserPoolId=event['userPoolId'],
            Username=event['userName'],
            UserAttributes=[{
                'Name': 'custom:last_login',
                'Value': datetime.now(timezone.utc).isoformat(),
            }],
        )
    except Exception as e:
        # Log but never re-raise — must not block login
        print(f"post_auth_trigger: failed to update last_login: {e}")

    return event
