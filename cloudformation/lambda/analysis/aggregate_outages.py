"""
Aggregate Outages Lambda
Queries recently analyzed posts from DynamoDB to detect outages.
Called after the Map state completes - reads directly from the analysis
results table rather than receiving the processed posts array.
"""
import boto3
import os
import time

dynamodb = boto3.resource('dynamodb')


def lambda_handler(event, context):
    try:
        analysis_table = dynamodb.Table(os.environ['ANALYSIS_RESULTS_TABLE'])
        raw_posts_table = dynamodb.Table(os.environ['RAW_POSTS_TABLE'])

        # Query for recently analyzed outage posts using platform-timestamp GSI
        cutoff_ms = int((time.time() - 1800) * 1000)

        outages_detected = {}
        processed_count = 0
        filtered_count = 0

        for platform in ['twitter', 'reddit', 'tripadvisor']:
            query_kwargs = {
                'IndexName': 'platform-timestamp-index',
                'KeyConditionExpression': 'platform = :platform AND #ts > :cutoff',
                'FilterExpression': 'issueType = :outage AND size(keywordMatches) > :zero',
                'ExpressionAttributeNames': {'#ts': 'timestamp'},
                'ExpressionAttributeValues': {
                    ':platform': platform,
                    ':cutoff': cutoff_ms,
                    ':outage': 'outage',
                    ':zero': 0,
                },
                'ProjectionExpression': 'platformSourceId, timestampPostId, issueType, keywordMatches, platform, postId',
            }

            while True:
                response = analysis_table.query(**query_kwargs)
                for item in response.get('Items', []):
                    processed_count += 1
                    keyword_matches = item.get('keywordMatches', [])

                    if platform not in outages_detected:
                        outages_detected[platform] = {'count': 0, 'posts': []}

                    outages_detected[platform]['count'] += 1

                    try:
                        post_resp = raw_posts_table.get_item(
                            Key={
                                'platformSourceId': item['platformSourceId'],
                                'timestampPostId': item['timestampPostId'],
                            }
                        )
                        if 'Item' in post_resp:
                            full = post_resp['Item']
                            outages_detected[platform]['posts'].append({
                                'postId': full.get('postId'),
                                'commentId': full.get('commentId', ''),
                                'content': full.get('content', ''),
                                'author': full.get('author', ''),
                                'url': full.get('url', ''),
                                'timestamp': full.get('timestamp', 0),
                                'sentiment_score': 0.0,
                                'keywordMatches': keyword_matches,
                            })
                    except Exception as e:
                        print(f"Error fetching post details: {e}")

                if 'LastEvaluatedKey' not in response:
                    break
                query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']

        has_outages = len(outages_detected) > 0

        if has_outages:
            for platform, data in outages_detected.items():
                print(f"Outages detected for {platform}: {data['count']} posts")

        return {
            'statusCode': 200,
            'processed': processed_count,
            'filtered': filtered_count,
            'hasOutages': has_outages,
            'outagesDetected': outages_detected,
        }

    except Exception as e:
        print(f"Error aggregating outages: {e}")
        return {
            'statusCode': 500,
            'error': str(e),
            'processed': 0,
            'filtered': 0,
            'hasOutages': False,
            'outagesDetected': {},
        }
