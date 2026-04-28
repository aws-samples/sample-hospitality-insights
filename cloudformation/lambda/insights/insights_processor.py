"""
Insights Processor Lambda Function

Processes a single post and its comments to generate insights using Bedrock.
Fetches post and comment data from DynamoDB based on postId.
Stores each insight as a separate DynamoDB item.
"""

import json
import os
import time
import boto3
from typing import Dict, Any, List

from table_resolver import get_analysis_results_table, get_insights_table

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
bedrock_runtime = boto3.client('bedrock-runtime', region_name='us-east-1')

# Bedrock model
BEDROCK_MODEL_ID = os.environ.get('BEDROCK_MODEL_ID', 'us.anthropic.claude-sonnet-4-6')


def fetch_post_and_comments(post_id: str, base_url: str) -> Dict[str, Any]:
    """
    Fetch post and all its comments from DynamoDB using postId GSI.
    Returns dict with 'post' and 'comments' keys.
    """
    table = get_analysis_results_table()
    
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
    
    print(f"Found post {post_id} with {len(comments)} comments")
    
    return {
        'post': post,
        'comments': comments
    }


def generate_insights_for_post(post: Dict[str, Any], comments: list) -> Dict[str, Any]:
    """
    Use Bedrock to analyze a post and its comments to generate insights.
    """
    # Build context for Bedrock
    post_content = post.get('content', '')
    post_author = post.get('author', 'Unknown')
    post_sentiment = post.get('sentimentType', 'neutral')
    
    comments_text = []
    for i, comment in enumerate(comments[:20], 1):  # Limit to 20 comments
        comment_content = comment.get('content', '')
        comment_author = comment.get('author', 'Unknown')
        comment_sentiment = comment.get('sentimentType', 'neutral')
        comments_text.append(f"{i}. [{comment_sentiment}] {comment_author}: {comment_content}")
    
    # Create prompt for Bedrock
    prompt = f"""Analyze this social media post and its comments to provide actionable insights.

POST:
Author: {post_author}
Sentiment: {post_sentiment}
Content: {post_content}

COMMENTS ({len(comments)} total, showing first {len(comments_text)}):
{chr(10).join(comments_text)}

Please provide:
1. TOPIC: What is this post primarily discussing? (1-2 sentences)
2. KEY INSIGHTS: What are the main themes, concerns, or sentiments expressed? (3-5 bullet points)
3. RECOMMENDATIONS: What actions should be taken to address customer concerns or improve their experience? (3-5 specific, actionable recommendations)

Format your response as JSON:
{{
  "topic": "Brief description of what the post is about",
  "insights": ["Insight 1", "Insight 2", "Insight 3"],
  "recommendations": ["Recommendation 1", "Recommendation 2", "Recommendation 3"]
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
                'max_tokens': 2000,
                'temperature': 0.3,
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
        # Handle cases where model wraps JSON in markdown code blocks
        if '```json' in content:
            content = content.split('```json')[1].split('```')[0].strip()
        elif '```' in content:
            content = content.split('```')[1].split('```')[0].strip()
        
        insights_data = json.loads(content)
        
        return {
            'topic': insights_data.get('topic', 'No topic identified'),
            'insights': insights_data.get('insights', []),
            'recommendations': insights_data.get('recommendations', []),
            'commentCount': len(comments)
        }
        
    except Exception as e:
        print(f"Error generating insights (modelId: {BEDROCK_MODEL_ID}): {str(e)}")
        return {
            'topic': 'Error generating insights',
            'insights': [f'Error: {str(e)}'],
            'recommendations': [],
            'commentCount': len(comments)
        }


def lambda_handler(event, context):
    """
    Process a single post to generate insights and store in DynamoDB.
    
    Expected input:
    {
        "postId": "reddit_post_abc123",
        "url": "https://..."
    }
    
    Returns:
    {
        "postId": "...",
        "status": "success"
    }
    """
    try:
        post_id = event.get('postId')
        url = event.get('url')
        
        if not post_id or not url:
            raise ValueError('Missing required parameters: postId, url')
        
        print(f"Processing post: {post_id}")
        
        # Fetch post and comments from DynamoDB
        data = fetch_post_and_comments(post_id, url)
        post = data['post']
        comments = data['comments']
        
        # Generate insights
        insights = generate_insights_for_post(post, comments)
        
        # Store insight in DynamoDB (keyed by postId for deduplication)
        table = get_insights_table()
        table.put_item(Item={
            'postId': post_id,
            'url': url,
            'author': post.get('author', 'Unknown'),
            'content': post.get('content', ''),
            'timestamp': int(post.get('timestamp', 0)),
            'platform': post.get('platform', 'unknown'),
            'sentimentType': post.get('sentimentType', 'neutral'),
            'topic': insights['topic'],
            'insights': insights['insights'],
            'recommendations': insights['recommendations'],
            'commentCount': insights['commentCount'],
            'generatedAt': int(time.time() * 1000)
        })
        
        print(f"Stored insight for post {post_id}")
        
        return {
            'postId': post_id,
            'status': 'success'
        }
        
    except Exception as e:
        print(f"Error processing post: {str(e)}")
        raise

