"""
Table Configuration API
Manages the active table configuration (regular vs scrubbed/demo mode)
"""
import json
import boto3
import os
from decimal import Decimal
from auth_utils import create_error_response, require_admin, require_admin_or_poweruser

dynamodb = boto3.resource('dynamodb')
stepfunctions = boto3.client('stepfunctions')
table_config_table = dynamodb.Table(os.environ['TABLE_CONFIG_TABLE'])
DATA_TRANSFORM_STATE_MACHINE_ARN = os.environ.get('DATA_TRANSFORM_STATE_MACHINE_ARN', '')


class DecimalEncoder(json.JSONEncoder):
    def default(self, o):
        if isinstance(o, Decimal):
            return float(o)
        return super().default(o)


def get_table_config():
    """Get current table configuration"""
    response = table_config_table.get_item(Key={'configId': 'active-tables'})
    
    if 'Item' not in response:
        # Return defaults if not configured
        return {
            'demoMode': False,
            'analysisResultsTable': os.environ['DEFAULT_ANALYSIS_TABLE'],
            'insightsTable': os.environ['DEFAULT_INSIGHTS_TABLE']
        }
    
    return response['Item']


def set_demo_mode(enabled: bool):
    """Toggle demo mode (scrubbed tables) on or off"""
    project_name = os.environ['PROJECT_NAME']
    environment = os.environ['ENVIRONMENT']
    
    if enabled:
        analysis_table = f"{project_name}-analysis-results-scrubbed"
        insights_table = f"{project_name}-insights-scrubbed"
    else:
        analysis_table = f"{project_name}-analysis-results-{environment}"
        insights_table = f"{project_name}-insights-{environment}"
    
    table_config_table.put_item(Item={
        'configId': 'active-tables',
        'demoMode': enabled,
        'analysisResultsTable': analysis_table,
        'insightsTable': insights_table
    })
    
    return {
        'demoMode': enabled,
        'analysisResultsTable': analysis_table,
        'insightsTable': insights_table
    }


def lambda_handler(event, context):
    """
    Handle table configuration requests
    
    GET /admin/table-config - Get current configuration
    PUT /admin/table-config - Update configuration
    """
    try:
        http_method = event.get('httpMethod', event.get('requestContext', {}).get('http', {}).get('method', 'GET'))
        if http_method == 'GET':
            auth_error = require_admin_or_poweruser(event)
        else:
            auth_error = require_admin(event)
        if auth_error:
            return auth_error
        
        if http_method == 'GET':
            config = get_table_config()
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps(config, cls=DecimalEncoder)
            }
        
        elif http_method == 'PUT':
            body = json.loads(event.get('body', '{}'))
            demo_mode = body.get('demoMode', False)
            
            config = set_demo_mode(demo_mode)
            
            return {
                'statusCode': 200,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps(config, cls=DecimalEncoder)
            }
        
        elif http_method == 'POST':
            # Trigger the data transform state machine (scrub run)
            if not DATA_TRANSFORM_STATE_MACHINE_ARN:
                return {
                    'statusCode': 500,
                    'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'},
                    'body': json.dumps({'error': 'DATA_TRANSFORM_STATE_MACHINE_ARN not configured'})
                }
            response = stepfunctions.start_execution(
                stateMachineArn=DATA_TRANSFORM_STATE_MACHINE_ARN
            )
            return {
                'statusCode': 200,
                'headers': {'Content-Type': 'application/json', 'Access-Control-Allow-Origin': '*'},
                'body': json.dumps({'executionArn': response['executionArn'], 'status': 'started'})
            }
        
        else:
            return {
                'statusCode': 405,
                'headers': {
                    'Content-Type': 'application/json',
                    'Access-Control-Allow-Origin': '*'
                },
                'body': json.dumps({'error': 'Method not allowed'})
            }
    
    except Exception as e:
        print(f"Error: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({'error': str(e)})
        }
