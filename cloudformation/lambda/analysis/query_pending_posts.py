"""
Query Pending Posts Lambda
Scans RawPosts for pending_analysis items, writes post keys as JSONL to S3,
and returns the S3 location for the Step Functions Map state ItemReader.
"""
import json
import boto3
import os
import time

dynamodb = boto3.resource('dynamodb')
s3 = boto3.client('s3')


def lambda_handler(event, context):
    raw_posts_table_name = os.environ.get('RAW_POSTS_TABLE')
    bucket = os.environ.get('PENDING_POSTS_BUCKET')

    if not raw_posts_table_name:
        return {'statusCode': 500, 'error': 'RAW_POSTS_TABLE not set'}
    if not bucket:
        return {'statusCode': 500, 'error': 'PENDING_POSTS_BUCKET not set'}

    table = dynamodb.Table(raw_posts_table_name)
    post_keys = []

    # Query using status GSI instead of full table scan
    query_kwargs = {
        'IndexName': 'status-timestampPostId-index',
        'KeyConditionExpression': '#status = :status',
        'ExpressionAttributeNames': {'#status': 'status'},
        'ExpressionAttributeValues': {':status': 'pending_analysis'},
    }

    while True:
        response = table.query(**query_kwargs)
        for item in response.get('Items', []):
            post_keys.append({
                'platformSourceId': item['platformSourceId'],
                'timestampPostId': item['timestampPostId']
            })
        if 'LastEvaluatedKey' not in response:
            break
        query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']

    count = len(post_keys)
    print(f"Found {count} pending posts")

    key = f"pending-posts/{int(time.time() * 1000)}.jsonl"
    jsonl_body = '\n'.join(json.dumps(k) for k in post_keys)
    s3.put_object(Bucket=bucket, Key=key, Body=jsonl_body.encode('utf-8'))

    return {
        'statusCode': 200,
        'count': count,
        'bucket': bucket,
        'key': key
    }
