"""Scan Insights Keys Lambda
Scans both source and destination Insights tables, computes the
set-difference, and writes only new (not-yet-scrubbed) postIds to S3."""
import boto3
import os
import json

dynamodb = boto3.client('dynamodb')
s3 = boto3.client('s3')


def scan_post_ids(table_name):
    """Scan a table and return a set of postId strings."""
    keys = set()
    last_evaluated_key = None
    while True:
        scan_kwargs = {
            'TableName': table_name,
            'ProjectionExpression': 'postId',
        }
        if last_evaluated_key:
            scan_kwargs['ExclusiveStartKey'] = last_evaluated_key
        response = dynamodb.scan(**scan_kwargs)
        for item in response.get('Items', []):
            keys.add(item['postId']['S'])
        last_evaluated_key = response.get('LastEvaluatedKey')
        if not last_evaluated_key:
            break
    return keys


def lambda_handler(event, context):
    source_table = os.environ['SOURCE_INSIGHTS_TABLE']
    dest_table = os.environ['DEST_INSIGHTS_TABLE']
    bucket_name = os.environ['OUTPUT_BUCKET']
    output_key = f"scan-results/insights-{context.aws_request_id}.jsonl"

    source_keys = scan_post_ids(source_table)
    dest_keys = scan_post_ids(dest_table)

    new_keys = source_keys - dest_keys
    print(f"Source: {len(source_keys)}, Scrubbed: {len(dest_keys)}, New to process: {len(new_keys)}")

    jsonl_content = '\n'.join(json.dumps({'postId': post_id}) for post_id in new_keys)
    s3.put_object(
        Bucket=bucket_name,
        Key=output_key,
        Body=jsonl_content.encode('utf-8')
    )

    return {
        'bucket': bucket_name,
        'key': output_key,
        'count': len(new_keys)
    }
