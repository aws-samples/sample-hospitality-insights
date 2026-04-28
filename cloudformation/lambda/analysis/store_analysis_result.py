"""
Store Analysis Result Lambda
Stores analyzed post in AnalysisResults table
"""
import json
import boto3
import os
import time
from decimal import Decimal

dynamodb = boto3.resource('dynamodb')
comprehend = boto3.client('comprehend', region_name=os.environ.get('AWS_REGION', 'us-east-1'))


def extract_locations(text: str) -> list:
    """Extract location entities from text using Comprehend. Returns [] on any error."""
    if not text or not text.strip():
        return []
    try:
        content_bytes = text.encode('utf-8')[:4900]
        content = content_bytes.decode('utf-8', errors='ignore')
        response = comprehend.detect_entities(Text=content, LanguageCode='en')
        locations = list({
            e['Text'].strip()
            for e in response.get('Entities', [])
            if e['Type'] == 'LOCATION' and e.get('Score', 0) >= 0.85 and e['Text'].strip()
        })
        return locations
    except Exception as e:
        print(f"Location extraction failed (non-fatal): {str(e)}")
        return []

def lambda_handler(event, context):
    """
    Store analysis result in DynamoDB
    
    Input: { platformSourceId, timestampPostId, sentiment, issueClassification }
    Output: { platformSourceId, timestampPostId, stored }
    """
    try:
        platform_source_id = event['platformSourceId']
        timestamp_post_id = event['timestampPostId']
        sentiment = event['sentiment']
        issue_classification = event['issueClassification']
        
        # Get post from raw table
        raw_posts_table = dynamodb.Table(os.environ['RAW_POSTS_TABLE'])
        response = raw_posts_table.get_item(
            Key={
                'platformSourceId': platform_source_id,
                'timestampPostId': timestamp_post_id
            }
        )
        
        if 'Item' not in response:
            return {
                'statusCode': 404,
                'error': 'Post not found'
            }
        
        post = response['Item']
        
        # Get keyword matches
        from keyword_matcher import match_keywords_and_hashtags
        matches = match_keywords_and_hashtags(post.get('content', ''))

        # Extract locations (non-fatal — empty list on failure)
        location_matches = extract_locations(post.get('content', ''))
        
        # Store in analysis table
        analysis_table = dynamodb.Table(os.environ['ANALYSIS_RESULTS_TABLE'])
        
        # Calculate TTL (90 days from now)
        ttl = int(time.time()) + (90 * 24 * 60 * 60)
        
        # Use commentId if present, otherwise use postId
        unique_id = post.get('commentId', post.get('postId', timestamp_post_id))
        
        item = {
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'platform': post.get('platform', 'unknown'),
            'sourceId': post.get('sourceId', ''),
            'postId': post.get('postId', timestamp_post_id),
            'timestamp': post.get('timestamp', int(time.time() * 1000)),
            'content': post.get('content', ''),
            'author': post.get('author', ''),
            'url': post.get('url', ''),
            'sentimentType': sentiment['type'],
            'sentimentScore': Decimal(str(sentiment['score'])),
            'sentimentScorePositive': Decimal(str(sentiment['scores']['positive'])),
            'sentimentScoreNegative': Decimal(str(sentiment['scores']['negative'])),
            'sentimentScoreNeutral': Decimal(str(sentiment['scores']['neutral'])),
            'sentimentScoreMixed': Decimal(str(sentiment['scores']['mixed'])),
            'issueType': issue_classification['type'],
            'issueScore': Decimal(str(issue_classification['score'])),
            'keywordMatches': matches.get('keywordMatches', []),
            'hashtagMatches': matches.get('hashtagMatches', []),
            'brandMatches': matches.get('brandMatches', []),
            'locationMatches': location_matches,
            'ttl': ttl,
            'analyzedAt': int(time.time())
        }
        
        # Add commentId if present
        if 'commentId' in post:
            item['commentId'] = post['commentId']
        
        analysis_table.put_item(Item=item)
        
        # Update raw post status
        raw_posts_table.update_item(
            Key={
                'platformSourceId': platform_source_id,
                'timestampPostId': timestamp_post_id
            },
            UpdateExpression='SET #status = :status',
            ExpressionAttributeNames={'#status': 'status'},
            ExpressionAttributeValues={':status': 'analyzed'}
        )
        
        print(f"Stored analysis result for {unique_id}")
        
        # Return data needed for outage detection
        return {
            'statusCode': 200,
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'platform': post.get('platform', 'unknown'),
            'postId': post.get('postId', timestamp_post_id),
            'keywordMatches': matches.get('keywordMatches', []),
            'stored': True
        }
        
    except Exception as e:
        print(f"Error storing analysis result: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e),
            'platformSourceId': event.get('platformSourceId'),
            'timestampPostId': event.get('timestampPostId'),
            'stored': False
        }
