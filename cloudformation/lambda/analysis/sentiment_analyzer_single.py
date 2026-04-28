"""
Sentiment Analyzer Lambda (Single Post)
Analyzes sentiment for a single post using AWS Comprehend
"""
import json
import boto3
import os

comprehend = boto3.client('comprehend', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """
    Analyze sentiment for a single post
    
    Input: { platformSourceId, timestampPostId }
    Output: { platformSourceId, timestampPostId, sentiment }
    """
    try:
        platform_source_id = event['platformSourceId']
        timestamp_post_id = event['timestampPostId']
        
        # Get post from DynamoDB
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
        content = post.get('content', '')
        # Truncate to 4900 bytes (Comprehend limit is 5000 bytes, not chars)
        content_bytes = content.encode('utf-8')[:4900]
        content = content_bytes.decode('utf-8', errors='ignore')

        if not content.strip():
            return {
                'statusCode': 200,
                'platformSourceId': platform_source_id,
                'timestampPostId': timestamp_post_id,
                'sentiment': {'type': 'neutral', 'score': 0.0, 'scores': {'positive': 0.0, 'negative': 0.0, 'neutral': 1.0, 'mixed': 0.0}}
            }

        # Analyze sentiment
        sentiment_response = comprehend.detect_sentiment(
            Text=content,
            LanguageCode='en'
        )
        
        sentiment_result = {
            'type': sentiment_response['Sentiment'].lower(),
            'score': sentiment_response['SentimentScore'][sentiment_response['Sentiment'].title()],
            'scores': {
                'positive': sentiment_response['SentimentScore']['Positive'],
                'negative': sentiment_response['SentimentScore']['Negative'],
                'neutral': sentiment_response['SentimentScore']['Neutral'],
                'mixed': sentiment_response['SentimentScore']['Mixed']
            }
        }
        
        return {
            'statusCode': 200,
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'sentiment': sentiment_result
        }
        
    except Exception as e:
        print(f"Error analyzing sentiment: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e),
            'platformSourceId': event.get('platformSourceId'),
            'timestampPostId': event.get('timestampPostId')
        }
