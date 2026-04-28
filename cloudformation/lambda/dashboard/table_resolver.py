"""
Table Resolver
Resolves active table names based on configuration (supports demo mode toggle)
"""
import boto3
import os

dynamodb = boto3.resource('dynamodb')


def _get_config():
    """Get table configuration from DynamoDB"""
    try:
        table_config_table = dynamodb.Table(os.environ['TABLE_CONFIG_TABLE'])
        response = table_config_table.get_item(Key={'configId': 'active-tables'})
        
        if 'Item' in response:
            return response['Item']
        
        return {
            'demoMode': False,
            'analysisResultsTable': os.environ.get('ANALYSIS_RESULTS_TABLE'),
            'insightsTable': os.environ.get('INSIGHTS_TABLE')
        }
    
    except Exception as e:
        print(f"Error fetching table config, falling back to env vars: {str(e)}")
        return {
            'demoMode': False,
            'analysisResultsTable': os.environ.get('ANALYSIS_RESULTS_TABLE'),
            'insightsTable': os.environ.get('INSIGHTS_TABLE')
        }


def get_analysis_results_table():
    config = _get_config()
    table_name = config.get('analysisResultsTable')
    if not table_name:
        raise ValueError("Analysis results table name not configured")
    return dynamodb.Table(table_name)


def get_insights_table():
    config = _get_config()
    table_name = config.get('insightsTable')
    if not table_name:
        raise ValueError("Insights table name not configured")
    return dynamodb.Table(table_name)


def get_analysis_results_table_name():
    config = _get_config()
    return config.get('analysisResultsTable')


def get_insights_table_name():
    config = _get_config()
    return config.get('insightsTable')


def is_demo_mode():
    config = _get_config()
    return config.get('demoMode', False)


def clear_cache():
    pass
