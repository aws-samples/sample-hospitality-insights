"""
Insights Collector Lambda Function

Queries posts in a date range and returns a list of posts to process.
Filters out posts that already have insights to avoid duplication.
"""

import json
import os
import boto3
import time
from decimal import Decimal
from typing import Dict, List, Any
from collections import defaultdict

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')

ANALYSIS_RESULTS_TABLE = os.environ['ANALYSIS_RESULTS_TABLE']
INSIGHTS_TABLE = os.environ['INSIGHTS_TABLE']


def query_posts_in_date_range(start_time: int, end_time: int, sentiment: str = None) -> List[Dict[str, Any]]:
    """
    Query all posts and comments in the specified date range.
    Returns list of items from analysis-results table.
    """
    table = dynamodb.Table(ANALYSIS_RESULTS_TABLE)
    
    items = []
    scan_kwargs = {
        'FilterExpression': '#ts BETWEEN :start AND :end',
        'ExpressionAttributeNames': {'#ts': 'timestamp'},
        'ExpressionAttributeValues': {
            ':start': start_time,
            ':end': end_time
        }
    }
    
    while True:
        response = table.scan(**scan_kwargs)
        items.extend(response.get('Items', []))
        
        if 'LastEvaluatedKey' not in response:
            break
        scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
    
    print(f"Found {len(items)} total items in date range")
    return items


def group_by_parent_post(items: List[Dict[str, Any]], sentiment: str = None) -> List[Dict[str, str]]:
    """
    Group comments by their parent post.
    If sentiment filter is provided, only include posts with that sentiment.
    Returns list of post identifiers (postId and URL only).
    """
    posts_map = defaultdict(lambda: {'post': None, 'postId': None, 'url': None})
    
    for item in items:
        url = item.get('url', '')
        comment_id = item.get('commentId', '')
        post_id = item.get('postId', '')
        
        if not url:
            continue
        
        base_url = url.split('#')[0] if '#' in url else url
        
        if not comment_id:
            # This is a post - only add if it matches sentiment filter (or no filter)
            if sentiment is None or item.get('sentimentType') == sentiment:
                if posts_map[base_url]['post'] is None:
                    posts_map[base_url]['post'] = True
                    posts_map[base_url]['postId'] = post_id
                    posts_map[base_url]['url'] = base_url
    
    # Filter out entries with no post and return only identifiers
    result = []
    for url, data in posts_map.items():
        if data['post'] is not None:
            result.append({
                'postId': data['postId'],
                'url': data['url']
            })
    
    print(f"Grouped into {len(result)} unique posts" + (f" with sentiment={sentiment}" if sentiment else ""))
    return result


def filter_existing_insights(posts: List[Dict[str, str]], items: List[Dict[str, Any]]) -> List[Dict[str, str]]:
    """
    Filter posts based on whether they need insights generated or updated.
    Re-run insights if:
    - No insight exists yet
    - New comments have been added since last insight generation
    
    Returns only posts that need insights.
    """
    table = dynamodb.Table(INSIGHTS_TABLE)
    
    # Count comments per post from current data
    comment_counts = {}
    for item in items:
        comment_id = item.get('commentId', '')
        if comment_id:
            url = item.get('url', '')
            base_url = url.split('#')[0] if '#' in url else url
            comment_counts[base_url] = comment_counts.get(base_url, 0) + 1
    
    posts_needing_insights = []
    
    for post in posts:
        post_id = post.get('postId')
        url = post.get('url')
        current_comment_count = comment_counts.get(url, 0)
        
        # Check if insight already exists
        response = table.get_item(Key={'postId': post_id})
        
        if 'Item' not in response:
            # No insight exists, add to list
            posts_needing_insights.append(post)
            print(f"Post {post_id}: No insight exists, will generate")
        else:
            # Insight exists, check if comment count changed
            existing_comment_count = response['Item'].get('commentCount', 0)
            if current_comment_count > existing_comment_count:
                posts_needing_insights.append(post)
                print(f"Post {post_id}: New comments detected ({existing_comment_count} -> {current_comment_count}), will regenerate")
            else:
                print(f"Post {post_id}: Insight up-to-date, skipping")
    
    print(f"Filtered to {len(posts_needing_insights)} posts needing insights (skipped {len(posts) - len(posts_needing_insights)} up-to-date)")
    return posts_needing_insights


def lambda_handler(event, context):
    """
    Collect posts to process for insights generation.
    Filters out posts that already have insights.
    
    Expected input:
    {
        "startTime": 1234567890000,
        "endTime": 1234567890000,
        "sentiment": "positive|neutral|negative" (optional)
    }
    
    Returns:
    {
        "startTime": 1234567890000,
        "endTime": 1234567890000,
        "sentiment": "positive" (if provided),
        "posts": [{"postId": "...", "url": "..."}]
    }
    """
    try:
        start_time = event.get('startTime')
        end_time = event.get('endTime')
        sentiment = event.get('sentiment')
        
        if not all([start_time, end_time]):
            raise ValueError('Missing required parameters: startTime, endTime')
        
        print(f"Collecting posts for insights: {start_time} to {end_time}" + (f" (sentiment={sentiment})" if sentiment else ""))
        
        # Query posts in date range
        items = query_posts_in_date_range(start_time, end_time, sentiment)
        
        if not items:
            return {
                'startTime': start_time,
                'endTime': end_time,
                'posts': []
            }
        
        # Group by parent post
        posts_grouped = group_by_parent_post(items, sentiment)
        
        # Filter out posts that already have up-to-date insights
        posts_to_process = filter_existing_insights(posts_grouped, items)
        
        print(f"Collected {len(posts_to_process)} posts to process")
        
        result = {
            'startTime': start_time,
            'endTime': end_time,
            'posts': posts_to_process
        }
        if sentiment:
            result['sentiment'] = sentiment
        
        return result
        
    except Exception as e:
        print(f"Error collecting posts: {str(e)}")
        raise

