"""Scan Keys Lambda
Scans both source and destination AnalysisResults tables, computes the
set-difference, and writes only new (not-yet-scrubbed) keys to S3."""
import boto3
import os
import json

dynamodb = boto3.client('dynamodb')
s3 = boto3.client('s3')


def scan_primary_keys(table_name):
    """Scan a table and return a set of (platformSourceId, timestampPostId) tuples."""
    keys = set()
    last_evaluated_key = None
    while True:
        scan_kwargs = {
            'TableName': table_name,
            'ProjectionExpression': 'platformSourceId, timestampPostId',
        }
        if last_evaluated_key:
            scan_kwargs['ExclusiveStartKey'] = last_evaluated_key
        response = dynamodb.scan(**scan_kwargs)
        for item in response.get('Items', []):
            keys.add((item['platformSourceId']['S'], item['timestampPostId']['S']))
        last_evaluated_key = response.get('LastEvaluatedKey')
        if not last_evaluated_key:
            break
    return keys


def lambda_handler(event, context):
    source_table = os.environ['SOURCE_TABLE']
    dest_table = os.environ['DEST_TABLE']
    bucket_name = os.environ['OUTPUT_BUCKET']
    output_key = f"scan-results/{context.aws_request_id}.jsonl"

    source_keys = scan_primary_keys(source_table)
    dest_keys = scan_primary_keys(dest_table)

    # Only process keys that don't already exist in the scrubbed table
    new_keys = source_keys - dest_keys
    print(f"Source: {len(source_keys)}, Scrubbed: {len(dest_keys)}, New to process: {len(new_keys)}")

    jsonl_content = '\n'.join(
        json.dumps({'platformSourceId': pk, 'timestampPostId': sk})
        for pk, sk in new_keys
    )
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
