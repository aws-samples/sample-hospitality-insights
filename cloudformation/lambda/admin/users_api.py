"""
Users API Lambda
Manages Cognito users: list, create, assign groups, delete
Admin-only access.
"""
import json
import boto3
import os
from auth_utils import require_admin, require_admin_or_poweruser, create_response, create_error_response

cognito = boto3.client('cognito-idp')
USER_POOL_ID = os.environ['USER_POOL_ID']
GROUPS = ['Admin', 'PowerUser', 'RegularUser']


def lambda_handler(event, context):
    http_method = event.get('httpMethod', '')
    path = event.get('path', '')

    if http_method == 'GET':
        auth_error = require_admin_or_poweruser(event)
    else:
        auth_error = require_admin(event)

    if auth_error:
        return auth_error

    try:
        if http_method == 'GET' and path == '/admin/users':
            return list_users()
        elif http_method == 'POST' and path == '/admin/users':
            return create_user(event)
        elif http_method == 'PUT' and '/admin/users/' in path:
            return update_user(event)
        elif http_method == 'DELETE' and '/admin/users/' in path:
            return delete_user(event)
        else:
            return create_error_response(404, 'Not found')
    except Exception as e:
        print(f"Error: {str(e)}")
        return create_error_response(500, str(e))


def list_users():
    """List all Cognito users with their groups and last activity."""
    users = []
    paginator = cognito.get_paginator('list_users')
    for page in paginator.paginate(UserPoolId=USER_POOL_ID):
        users.extend(page['Users'])

    # Build group membership map (paginate — API may return partial results)
    group_map = {}
    for group in GROUPS:
        try:
            params = {'UserPoolId': USER_POOL_ID, 'GroupName': group, 'Limit': 60}
            while True:
                resp = cognito.list_users_in_group(**params)
                for u in resp.get('Users', []):
                    username = u['Username']
                    group_map.setdefault(username, []).append(group)
                next_token = resp.get('NextToken')
                if not next_token:
                    break
                params['NextToken'] = next_token
        except Exception as e:
            print(f"Error listing group {group}: {e}")

    result = []
    for u in users:
        attrs = {a['Name']: a['Value'] for a in u.get('Attributes', [])}
        username = u['Username']
        result.append({
            'username': username,
            'email': attrs.get('email', ''),
            'name': attrs.get('name', ''),
            'customRole': attrs.get('custom:role', ''),
            'lastLogin': attrs.get('custom:last_login', None),
            'status': u.get('UserStatus', ''),
            'enabled': u.get('Enabled', True),
            'groups': group_map.get(username, []),
            'createdAt': u['UserCreateDate'].isoformat() if u.get('UserCreateDate') else None,
            'lastModified': u['UserLastModifiedDate'].isoformat() if u.get('UserLastModifiedDate') else None,
        })

    result.sort(key=lambda x: x['email'].lower())
    return create_response(200, {'users': result, 'count': len(result)})


def create_user(event):
    """Create a Cognito user and assign to a group."""
    body = json.loads(event.get('body', '{}'))
    email = body.get('email', '').strip()
    group = body.get('group', '').strip()
    name = body.get('name', '').strip()
    custom_role = body.get('customRole', '').strip()

    if not email:
        return create_error_response(400, 'email is required')
    if group not in GROUPS:
        return create_error_response(400, f'group must be one of: {", ".join(GROUPS)}')

    user_attributes = [
        {'Name': 'email', 'Value': email},
        {'Name': 'email_verified', 'Value': 'true'},
    ]
    if name:
        user_attributes.append({'Name': 'name', 'Value': name})
    if custom_role:
        user_attributes.append({'Name': 'custom:role', 'Value': custom_role})

    # Create user — Cognito sends a temp password email
    resp = cognito.admin_create_user(
        UserPoolId=USER_POOL_ID,
        Username=email,
        UserAttributes=user_attributes,
        DesiredDeliveryMediums=['EMAIL'],
    )
    username = resp['User']['Username']

    # Assign to group
    cognito.admin_add_user_to_group(
        UserPoolId=USER_POOL_ID,
        Username=username,
        GroupName=group,
    )

    attrs = {a['Name']: a['Value'] for a in resp['User'].get('Attributes', [])}
    return create_response(201, {
        'message': 'User created successfully',
        'user': {
            'username': username,
            'email': attrs.get('email', email),
            'name': attrs.get('name', name),
            'customRole': attrs.get('custom:role', custom_role),
            'status': resp['User'].get('UserStatus', ''),
            'groups': [group],
        }
    })


def delete_user(event):
    """Delete a Cognito user."""
    username = event['path'].split('/')[-1]
    cognito.admin_delete_user(UserPoolId=USER_POOL_ID, Username=username)
    return create_response(200, {'message': 'User deleted successfully'})


def update_user(event):
    """Update a Cognito user's attributes and/or group."""
    username = event['path'].split('/')[-1]
    body = json.loads(event.get('body', '{}'))

    # Update attributes if provided
    user_attributes = []
    if 'name' in body:
        user_attributes.append({'Name': 'name', 'Value': body['name'].strip()})
    if 'customRole' in body:
        user_attributes.append({'Name': 'custom:role', 'Value': body['customRole'].strip()})

    if user_attributes:
        cognito.admin_update_user_attributes(
            UserPoolId=USER_POOL_ID,
            Username=username,
            UserAttributes=user_attributes,
        )

    # Switch group if provided
    if 'group' in body:
        new_group = body['group'].strip()
        if new_group not in GROUPS:
            return create_error_response(400, f'group must be one of: {", ".join(GROUPS)}')

        # Remove from all current groups, add to new one
        for group in GROUPS:
            try:
                cognito.admin_remove_user_from_group(
                    UserPoolId=USER_POOL_ID,
                    Username=username,
                    GroupName=group,
                )
            except cognito.exceptions.ResourceNotFoundException:
                pass

        cognito.admin_add_user_to_group(
            UserPoolId=USER_POOL_ID,
            Username=username,
            GroupName=new_group,
        )

    return create_response(200, {'message': 'User updated successfully'})
