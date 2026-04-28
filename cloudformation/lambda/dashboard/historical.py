"""
Lambda function for historical dashboard data.
Provides historical trends with filtering by platform, sentiment, keywords, and time period.
"""
import json
import os
import time
from decimal import Decimal
from typing import Dict, List, Any, Optional
import boto3
from boto3.dynamodb.conditions import Key, Attr

from table_resolver import get_analysis_results_table

dynamodb = boto3.resource('dynamodb')




class DecimalEncoder(json.JSONEncoder):
    """Helper class to convert Decimal to float for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def get_time_range(period: str) -> tuple:
    """Convert period string to timestamp range."""
    current_time = int(time.time() * 1000)
    
    periods = {
        '24h': 24 * 60 * 60 * 1000,
        '7d': 7 * 24 * 60 * 60 * 1000,
        '30d': 30 * 24 * 60 * 60 * 1000,
        '90d': 90 * 24 * 60 * 60 * 1000,
    }
    
    duration = periods.get(period, periods['7d'])
    start_time = current_time - duration
    
    return start_time, current_time


def query_historical_data(
    start_time: int,
    end_time: int,
    platforms: Optional[List[str]] = None,
    sentiment_types: Optional[List[str]] = None,
    keywords: Optional[List[str]] = None
) -> List[Dict[str, Any]]:
    """
    Query historical analysis results using platform-timestamp GSI.
    Falls back to all platforms if none specified.
    """
    try:
        analysis_table = get_analysis_results_table()

        # Build optional filter expression for sentiment/keywords
        filter_parts = []
        expression_values = {}
        expression_names = {}

        if sentiment_types:
            filter_parts.append('sentimentType IN (' + ','.join([f':s{i}' for i in range(len(sentiment_types))]) + ')')
            for i, s in enumerate(sentiment_types):
                expression_values[f':s{i}'] = s

        if keywords:
            kw_conditions = []
            for i, kw in enumerate(keywords):
                kw_conditions.append(f'contains(keywordMatches, :k{i}) OR contains(hashtagMatches, :k{i}) OR contains(locationMatches, :k{i}) OR issueType = :k{i}')
                expression_values[f':k{i}'] = kw
            filter_parts.append('(' + ' OR '.join(kw_conditions) + ')')

        filter_expression = ' AND '.join(filter_parts) if filter_parts else None

        target_platforms = platforms if platforms else ['twitter', 'reddit', 'tripadvisor']

        items = []
        for platform in target_platforms:
            query_kwargs = {
                'IndexName': 'platform-timestamp-index',
                'KeyConditionExpression': Key('platform').eq(platform) & Key('timestamp').between(start_time, end_time),
            }
            if filter_expression:
                query_kwargs['FilterExpression'] = filter_expression
            if expression_values:
                query_kwargs['ExpressionAttributeValues'] = expression_values
            if expression_names:
                query_kwargs['ExpressionAttributeNames'] = expression_names

            while True:
                response = analysis_table.query(**query_kwargs)
                items.extend(response.get('Items', []))
                if 'LastEvaluatedKey' not in response:
                    break
                query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']

        return items
    except Exception as e:
        print(f"Error querying historical data: {str(e)}")
        return []


def aggregate_data_points(results: List[Dict[str, Any]], period: str) -> List[Dict[str, Any]]:
    """
    Aggregate results into time-series data points.
    Group by time buckets based on period.
    """
    # Determine bucket size
    bucket_sizes = {
        '24h': 60 * 60 * 1000,  # 1 hour
        '7d': 6 * 60 * 60 * 1000,  # 6 hours
        '30d': 24 * 60 * 60 * 1000,  # 1 day
        '90d': 24 * 60 * 60 * 1000,  # 1 day
    }
    bucket_size = bucket_sizes.get(period, bucket_sizes['7d'])
    
    # Group by bucket and platform
    buckets = {}
    
    for result in results:
        try:
            timestamp = result.get('timestamp', 0)
            if not timestamp:
                continue
                
            bucket_time = (timestamp // bucket_size) * bucket_size
            platform = result.get('platform', 'unknown')
            
            key = (bucket_time, platform)
            if key not in buckets:
                buckets[key] = {
                    'timestamp': bucket_time,
                    'platform': platform,
                    'sentimentDistribution': {'positive': 0, 'negative': 0, 'neutral': 0},
                    'count': 0
                }
            
            # Aggregate sentiment (map 'mixed' to 'neutral')
            sentiment_type = result.get('sentimentType', 'neutral')
            if sentiment_type == 'mixed':
                sentiment_type = 'neutral'
            
            if sentiment_type in buckets[key]['sentimentDistribution']:
                buckets[key]['sentimentDistribution'][sentiment_type] += 1
            
            buckets[key]['count'] += 1
        except Exception as e:
            print(f"Error aggregating result: {str(e)}")
            continue
    
    # Calculate percentages but keep the count
    data_points = []
    for bucket_data in buckets.values():
        count = bucket_data['count']
        if count > 0:
            for sentiment in bucket_data['sentimentDistribution']:
                bucket_data['sentimentDistribution'][sentiment] = (bucket_data['sentimentDistribution'][sentiment] / count) * 100
        # Keep count for frontend display
        data_points.append(bucket_data)
    
    # Sort by timestamp
    return sorted(data_points, key=lambda x: x['timestamp'])


def lambda_handler(event, context):
    """
    Lambda handler for historical dashboard data.
    Implements 30-second caching per unique query.
    Supports pagination for posts list.
    """
    try:
        print(f"Historical dashboard request: {json.dumps(event)}")
        
        # Parse query parameters
        params = event.get('queryStringParameters', {}) or {}
        period = params.get('period', '7d')
        platforms = params.get('platforms', '').split(',') if params.get('platforms') else None
        sentiment_types = params.get('sentimentTypes', '').split(',') if params.get('sentimentTypes') else None
        keywords = params.get('keywords', '').split(',') if params.get('keywords') else None
        posts_limit = int(params.get('postsLimit', '10'))
        posts_offset = int(params.get('postsOffset', '0'))
        
        print(f"Parsed params - period: {period}, platforms: {platforms}, sentiment_types: {sentiment_types}, keywords: {keywords}, limit: {posts_limit}, offset: {posts_offset}")
        
        # Clean up empty strings
        if platforms:
            platforms = [p.strip() for p in platforms if p.strip()]
        if sentiment_types:
            sentiment_types = [s.strip() for s in sentiment_types if s.strip()]
        if keywords:
            keywords = [k.strip() for k in keywords if k.strip()]
        
        # Get time range
        start_time, end_time = get_time_range(period)
        print(f"Time range: {start_time} to {end_time}")
        
        # Query data
        results = query_historical_data(start_time, end_time, platforms, sentiment_types, keywords)
        print(f"Query returned {len(results)} results")
        
        # Aggregate into data points (always needed)
        data_points = aggregate_data_points(results, period)
        print(f"Aggregated into {len(data_points)} data points")
        
        # Sort posts by timestamp (newest first)
        sorted_results = sorted(results, key=lambda x: x.get('timestamp', 0), reverse=True)
        total_posts = len(sorted_results)
        
        # Apply pagination
        paginated_results = sorted_results[posts_offset:posts_offset + posts_limit]
        has_more = (posts_offset + posts_limit) < total_posts
        
        # Transform posts to match frontend expectations
        transformed_posts = []
        for post in paginated_results:
            try:
                # Safely extract Decimal values with defaults
                sentiment_score = float(post.get('sentimentScore', 0)) if post.get('sentimentScore') is not None else 0.0
                sentiment_score_positive = float(post.get('sentimentScorePositive', 0)) if post.get('sentimentScorePositive') is not None else 0.0
                sentiment_score_negative = float(post.get('sentimentScoreNegative', 0)) if post.get('sentimentScoreNegative') is not None else 0.0
                sentiment_score_neutral = float(post.get('sentimentScoreNeutral', 0)) if post.get('sentimentScoreNeutral') is not None else 0.0
                sentiment_score_mixed = float(post.get('sentimentScoreMixed', 0)) if post.get('sentimentScoreMixed') is not None else 0.0
                issue_score = float(post.get('issueScore', 0)) if post.get('issueScore') is not None else 0.0
                
                transformed_post = {
                    'postId': post.get('postId', 'unknown'),
                    'platform': post.get('platform', 'unknown'),
                    'sourceId': post.get('sourceId', 'unknown'),
                    'author': post.get('author', 'unknown'),
                    'content': post.get('content', ''),
                    'timestamp': post.get('timestamp', 0),
                    'url': post.get('url', ''),
                    'sentiment': {
                        'type': post.get('sentimentType', 'neutral'),
                        'score': sentiment_score,
                        'scores': {
                            'positive': sentiment_score_positive,
                            'negative': sentiment_score_negative,
                            'neutral': sentiment_score_neutral,
                            'mixed': sentiment_score_mixed
                        }
                    },
                    'issueClassification': {
                        'type': post.get('issueType', 'none'),
                        'score': issue_score
                    },
                    'keywordMatches': post.get('keywordMatches', []),
                    'hashtagMatches': post.get('hashtagMatches', []),
                    'brandMatches': post.get('brandMatches', [])
                }
                
                # Add commentId if present
                if 'commentId' in post:
                    transformed_post['commentId'] = post['commentId']
                
                transformed_posts.append(transformed_post)
            except Exception as e:
                print(f"Error transforming post {post.get('postId', 'unknown')}: {str(e)}")
                # Skip malformed posts
                continue
        
        # Build response
        response_data = {
            'period': period,
            'dataPoints': data_points,
            'posts': transformed_posts,
            'totalPosts': total_posts,
            'hasMore': has_more,
        }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
                        'Access-Control-Allow-Methods': 'GET,OPTIONS',
            },
            'body': json.dumps(response_data, cls=DecimalEncoder)
        }
    
    except Exception as e:
        print(f"Error in historical dashboard: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }
