"""
Toxicity Checker Lambda
Uses Amazon Comprehend to detect SEXUAL content
"""
import json
import boto3
import os

comprehend = boto3.client('comprehend', region_name=os.environ.get('AWS_REGION', 'us-east-1'))
dynamodb = boto3.resource('dynamodb')

def lambda_handler(event, context):
    """
    Check if post contains SEXUAL content using Comprehend
    
    Input: { platformSourceId, timestampPostId }
    Output: { platformSourceId, timestampPostId, isToxic, reason }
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

        if not content.strip():
            return {
                'statusCode': 200,
                'platformSourceId': platform_source_id,
                'timestampPostId': timestamp_post_id,
                'isToxic': False,
                'reason': None
            }

        # Check for SEXUAL content using Comprehend
        is_toxic = False
        reason = None
        
        try:
            # Truncate to 990 bytes to safely stay under Comprehend's 1000-byte limit
            encoded = content.encode('utf-8')[:990]
            truncated = encoded.decode('utf-8', errors='ignore')
            toxicity_response = comprehend.detect_toxic_content(
                TextSegments=[{'Text': truncated}],
                LanguageCode='en'
            )
            
            if toxicity_response.get('ResultList'):
                result = toxicity_response['ResultList'][0]
                labels = result.get('Labels', [])
                
                # Log all toxicity scores for debugging
                print(f"Toxicity labels for post {timestamp_post_id}: {json.dumps(labels)}")
                
                for label in labels:
                    label_name = label.get('Name', '')
                    score = label.get('Score', 0.0)
                    
                    # Only filter SEXUAL content with high score (>0.5)
                    if label_name == 'SEXUAL' and score > 0.5:
                        is_toxic = True
                        reason = f"Sexual content detected (score: {score:.2f})"
                        print(f"Filtering post: {reason}")
                        break
        
        except Exception as e:
            print(f"Error in toxicity detection: {str(e)}")
            # Continue with not toxic if detection fails
        
        # If toxic, mark in raw table
        if is_toxic:
            raw_posts_table.update_item(
                Key={
                    'platformSourceId': platform_source_id,
                    'timestampPostId': timestamp_post_id
                },
                UpdateExpression='SET #status = :status, filterReason = :reason, filterType = :type',
                ExpressionAttributeNames={'#status': 'status'},
                ExpressionAttributeValues={
                    ':status': 'filtered',
                    ':reason': reason,
                    ':type': 'EXPLICIT'
                }
            )
        
        return {
            'statusCode': 200,
            'platformSourceId': platform_source_id,
            'timestampPostId': timestamp_post_id,
            'isToxic': is_toxic,
            'reason': reason
        }
        
    except Exception as e:
        print(f"Error in toxicity check: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e),
            'platformSourceId': event.get('platformSourceId'),
            'timestampPostId': event.get('timestampPostId')
        }
