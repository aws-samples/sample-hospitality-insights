"""
Outage Verification Lambda Function

Performs thorough outage verification using Bedrock with full post and comment context.
Called by Step Functions when initial analysis detects potential outages.
"""

import json
import os
import boto3
from typing import Dict, Any, List

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-east-1')

ANALYSIS_RESULTS_TABLE = os.environ['ANALYSIS_RESULTS_TABLE']
BEDROCK_MODEL_ID = os.environ.get('BEDROCK_MODEL_ID', 'us.anthropic.claude-sonnet-4-6')


def fetch_post_and_comments(post_id: str) -> Dict[str, Any]:
    """
    Fetch post and all its comments from DynamoDB using postId GSI.
    Returns dict with 'post' and 'comments' keys.
    """
    table = dynamodb.Table(ANALYSIS_RESULTS_TABLE)
    
    # Query using postId GSI
    post = None
    comments = []
    
    query_kwargs = {
        'IndexName': 'postId-index',
        'KeyConditionExpression': 'postId = :post_id',
        'ExpressionAttributeValues': {':post_id': post_id}
    }
    
    while True:
        response = table.query(**query_kwargs)
        
        for item in response.get('Items', []):
            if item.get('commentId'):
                # This is a comment
                comments.append(item)
            else:
                # This is the post
                post = item
        
        if 'LastEvaluatedKey' not in response:
            break
        query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
    
    if not post:
        raise ValueError(f"Post not found: {post_id}")
    
    print(f"Found post {post_id} with {len(comments)} comments for verification")
    
    return {
        'post': post,
        'comments': comments
    }


def verify_outage_with_bedrock(post: Dict[str, Any], comments: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Use Bedrock to thoroughly analyze if the post describes a service outage.
    """
    # Build context for Bedrock
    post_content = post.get('content', '')
    post_author = post.get('author', 'Unknown')
    
    comments_text = []
    for i, comment in enumerate(comments[:20], 1):  # Limit to 20 comments
        comment_content = comment.get('content', '')
        comment_author = comment.get('author', 'Unknown')
        comments_text.append(f"{i}. {comment_author}: {comment_content}")
    
    # Create prompt for Bedrock
    prompt = f"""Analyze this social media post and its comments to determine if it describes a SERVICE OUTAGE or TECHNICAL FAILURE.

POST:
Author: {post_author}
Content: {post_content}

COMMENTS ({len(comments)} total, showing first {len(comments_text)}):
{chr(10).join(comments_text) if comments_text else 'No comments'}

A SERVICE OUTAGE means:
- Users are unable to access or use a service/platform/website
- A system, application, or service is down or not working
- Technical failures preventing normal operation
- Widespread technical issues affecting multiple users

NOT an outage:
- General complaints or negative feedback
- Feature requests or suggestions
- User errors or misunderstandings
- Slow performance (unless it's preventing use entirely)
- Individual account issues
- Planned maintenance announcements

Based on the post and comments, is this describing a SERVICE OUTAGE?

Respond with ONLY a JSON object:
{{
  "is_outage": true or false,
  "confidence": "high" or "medium" or "low",
  "reasoning": "Brief explanation of your decision"
}}"""

    try:
        # Call Bedrock
        print(f"Invoking Bedrock with modelId: {BEDROCK_MODEL_ID}")
        response = bedrock_runtime.invoke_model(
            modelId=BEDROCK_MODEL_ID,
            contentType='application/json',
            accept='application/json',
            body=json.dumps({
                'anthropic_version': 'bedrock-2023-05-31',
                'max_tokens': 500,
                'temperature': 0.1,
                'messages': [
                    {
                        'role': 'user',
                        'content': prompt
                    }
                ]
            })
        )
        
        # Parse response
        response_body = json.loads(response['body'].read())
        content = response_body['content'][0]['text']
        
        # Extract JSON from response
        if '```json' in content:
            content = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            content = content.split('```')[1].split('```')[0].strip()
        
        result = json.loads(content)
        
        return {
            'is_outage': result.get('is_outage', False),
            'confidence': result.get('confidence', 'low'),
            'reasoning': result.get('reasoning', 'No reasoning provided')
        }
        
    except Exception as e:
        print(f"Error calling Bedrock (modelId: {BEDROCK_MODEL_ID}): {str(e)}")
        # Default to true on error to avoid missing real outages
        return {
            'is_outage': True,
            'confidence': 'low',
            'reasoning': f'Error during verification: {str(e)}'
        }


def lambda_handler(event, context):
    """
    Verify potential outages using thorough analysis with Bedrock.
    
    Expected input:
    {
        "outagesDetected": {
            "reddit": {
                "count": 2,
                "posts": [
                    {"postId": "...", "commentId": "...", ...},
                    {"postId": "...", ...}
                ]
            }
        }
    }
    
    Returns:
    {
        "confirmedOutages": {
            "reddit": {
                "count": 1,
                "posts": [...]
            }
        }
    }
    """
    try:
        outages_detected = event.get('outagesDetected', {})
        
        if not outages_detected:
            print("No outages to verify")
            return {
                'confirmedOutages': {}
            }
        
        confirmed_outages = {}
        
        # Process each platform's outages
        for platform, outage_data in outages_detected.items():
            posts_to_verify = outage_data.get('posts', [])
            
            print(f"Verifying {len(posts_to_verify)} potential outages for {platform}")
            
            confirmed_posts = []
            
            for post_detail in posts_to_verify:
                post_id = post_detail.get('postId')
                
                try:
                    # Fetch post and all comments
                    data = fetch_post_and_comments(post_id)
                    post = data['post']
                    comments = data['comments']
                    
                    # Verify with Bedrock
                    verification = verify_outage_with_bedrock(post, comments)
                    
                    is_outage = verification['is_outage']
                    confidence = verification['confidence']
                    reasoning = verification['reasoning']
                    
                    print(f"Post {post_id}: is_outage={is_outage}, confidence={confidence}, reasoning={reasoning}")
                    
                    if is_outage:
                        # Outage confirmed
                        confirmed_posts.append(post_detail)
                    else:
                        print(f"Outage NOT confirmed for {post_id}, filtering out")
                        
                except Exception as e:
                    print(f"Error verifying post {post_id}: {str(e)}")
                    # On error, include the post to avoid missing real outages
                    confirmed_posts.append(post_detail)
            
            # Only add platform if there are confirmed outages
            if confirmed_posts:
                confirmed_outages[platform] = {
                    'count': len(confirmed_posts),
                    'posts': confirmed_posts
                }
                print(f"Confirmed {len(confirmed_posts)} outages for {platform}")
            else:
                print(f"No outages confirmed for {platform}")
        
        return {
            'confirmedOutages': confirmed_outages
        }
        
    except Exception as e:
        print(f"Error in outage verification: {str(e)}")
        # Return original outages on error to avoid missing alerts
        return {
            'confirmedOutages': event.get('outagesDetected', {})
        }
