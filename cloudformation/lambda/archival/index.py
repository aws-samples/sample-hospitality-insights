"""
Data Archival Lambda Function
Archives data older than 90 days from DynamoDB to S3 Glacier
"""
import json
import os
import boto3
from datetime import datetime, timedelta
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')

ENVIRONMENT = os.environ['ENVIRONMENT']
RAW_POSTS_TABLE = os.environ['RAW_POSTS_TABLE']
ANALYSIS_RESULTS_TABLE = os.environ['ANALYSIS_RESULTS_TABLE']
ARCHIVAL_BUCKET = os.environ['ARCHIVAL_BUCKET']
RETENTION_DAYS = int(os.environ.get('RETENTION_DAYS', '90'))


class DecimalEncoder(json.JSONEncoder):
    """Helper class to convert Decimal to int/float for JSON serialization"""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return int(obj) if obj % 1 == 0 else float(obj)
        return super(DecimalEncoder, self).default(obj)


def lambda_handler(event, context):
    """
    Main handler for data archival
    Runs daily to archive data older than RETENTION_DAYS
    """
    print(f"Starting data archival job for environment: {ENVIRONMENT}")
    
    # Calculate cutoff timestamp (90 days ago)
    cutoff_date = datetime.now() - timedelta(days=RETENTION_DAYS)
    cutoff_timestamp = int(cutoff_date.timestamp() * 1000)  # milliseconds
    
    print(f"Archiving data older than: {cutoff_date.isoformat()} (timestamp: {cutoff_timestamp})")
    
    # Archive raw posts
    raw_posts_archived = archive_table_data(
        table_name=RAW_POSTS_TABLE,
        cutoff_timestamp=cutoff_timestamp,
        s3_prefix='raw-posts'
    )
    
    # Archive analysis results
    analysis_results_archived = archive_table_data(
        table_name=ANALYSIS_RESULTS_TABLE,
        cutoff_timestamp=cutoff_timestamp,
        s3_prefix='analysis-results'
    )
    
    result = {
        'statusCode': 200,
        'body': json.dumps({
            'message': 'Data archival completed successfully',
            'cutoff_date': cutoff_date.isoformat(),
            'raw_posts_archived': raw_posts_archived,
            'analysis_results_archived': analysis_results_archived
        })
    }
    
    print(f"Archival complete: {result}")
    return result


def archive_table_data(table_name, cutoff_timestamp, s3_prefix):
    """
    Archive data from a DynamoDB table to S3
    
    Args:
        table_name: Name of the DynamoDB table
        cutoff_timestamp: Timestamp cutoff (milliseconds)
        s3_prefix: S3 key prefix for archived data
    
    Returns:
        Number of items archived
    """
    table = dynamodb.Table(table_name)
    items_archived = 0
    batch_size = 100
    
    try:
        # Scan table for old items
        # Note: In production, consider using parallel scans for better performance
        response = table.scan(
            FilterExpression='#ts < :cutoff',
            ExpressionAttributeNames={'#ts': 'timestamp'},
            ExpressionAttributeValues={':cutoff': cutoff_timestamp},
            Limit=batch_size
        )
        
        items = response.get('Items', [])
        
        while items:
            # Archive batch to S3
            if items:
                archive_batch_to_s3(items, s3_prefix, cutoff_timestamp)
                items_archived += len(items)
                print(f"Archived {len(items)} items from {table_name}")
            
            # Check for more items
            if 'LastEvaluatedKey' in response:
                response = table.scan(
                    FilterExpression='#ts < :cutoff',
                    ExpressionAttributeNames={'#ts': 'timestamp'},
                    ExpressionAttributeValues={':cutoff': cutoff_timestamp},
                    ExclusiveStartKey=response['LastEvaluatedKey'],
                    Limit=batch_size
                )
                items = response.get('Items', [])
            else:
                break
        
        print(f"Total items archived from {table_name}: {items_archived}")
        return items_archived
        
    except Exception as e:
        print(f"Error archiving data from {table_name}: {str(e)}")
        raise


def archive_batch_to_s3(items, s3_prefix, cutoff_timestamp):
    """
    Archive a batch of items to S3
    
    Args:
        items: List of DynamoDB items
        s3_prefix: S3 key prefix
        cutoff_timestamp: Timestamp for organizing archived data
    """
    # Create S3 key with date-based partitioning
    archive_date = datetime.fromtimestamp(cutoff_timestamp / 1000)
    s3_key = f"{s3_prefix}/year={archive_date.year}/month={archive_date.month:02d}/day={archive_date.day:02d}/data-{datetime.now().isoformat()}.json"
    
    # Convert items to JSON
    data = json.dumps(items, cls=DecimalEncoder, indent=2)
    
    try:
        # Upload to S3 with Glacier storage class
        s3.put_object(
            Bucket=ARCHIVAL_BUCKET,
            Key=s3_key,
            Body=data,
            StorageClass='GLACIER',
            ContentType='application/json'
        )
        print(f"Uploaded batch to s3://{ARCHIVAL_BUCKET}/{s3_key}")
        
    except Exception as e:
        print(f"Error uploading to S3: {str(e)}")
        raise
