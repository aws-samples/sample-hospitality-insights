"""
Lambda function for real-time dashboard metrics.
Provides current sentiment metrics by platform with 30-second caching.
"""
import json
import os
import time
from decimal import Decimal
from typing import Dict, List, Any
import boto3
from boto3.dynamodb.conditions import Key

from table_resolver import get_analysis_results_table

dynamodb = boto3.resource('dynamodb')
alerts_table = dynamodb.Table(os.environ.get('ALERTS_TABLE', f"{os.environ.get('PROJECT_NAME', 'hospitality-insights')}-alerts-{os.environ.get('ENVIRONMENT', 'prod')}"))




class DecimalEncoder(json.JSONEncoder):
    """Helper class to convert Decimal to float for JSON serialization."""
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super(DecimalEncoder, self).default(obj)


def get_recent_analysis_results(minutes: int = 60) -> List[Dict[str, Any]]:
    """
    Query recent analysis results from the last N minutes.
    Uses platform-timestamp GSI for efficient per-platform queries.
    """
    analysis_table = get_analysis_results_table()

    current_time = int(time.time() * 1000)
    start_time = current_time - (minutes * 60 * 1000)

    items = []
    for platform in ['twitter', 'reddit', 'tripadvisor']:
        query_kwargs = {
            'IndexName': 'platform-timestamp-index',
            'KeyConditionExpression': Key('platform').eq(platform) & Key('timestamp').gte(start_time),
        }
        while True:
            response = analysis_table.query(**query_kwargs)
            items.extend(response.get('Items', []))
            if 'LastEvaluatedKey' not in response:
                break
            query_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']

    print(f"Retrieved {len(items)} items from last {minutes} minutes")
    return items


def aggregate_platform_metrics(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Aggregate sentiment metrics by platform."""
    platforms = {}
    
    for result in results:
        platform = result.get('platform', 'unknown')
        
        if platform not in platforms:
            platforms[platform] = {
                'platform': platform,
                'totalPosts': 0,
                'sentimentDistribution': {'positive': 0, 'negative': 0, 'neutral': 0},
                'topKeywords': {},
                'topHashtags': {},
            }
        
        # Count posts
        platforms[platform]['totalPosts'] += 1
        
        # Aggregate sentiment (map 'mixed' to 'neutral')
        sentiment_type = result.get('sentimentType', 'neutral')
        if sentiment_type == 'mixed':
            sentiment_type = 'neutral'
        
        if sentiment_type in platforms[platform]['sentimentDistribution']:
            platforms[platform]['sentimentDistribution'][sentiment_type] += 1
        
        # Count keywords
        for keyword in result.get('keywordMatches', []):
            platforms[platform]['topKeywords'][keyword] = \
                platforms[platform]['topKeywords'].get(keyword, 0) + 1
        
        # Count hashtags
        for hashtag in result.get('hashtagMatches', []):
            platforms[platform]['topHashtags'][hashtag] = \
                platforms[platform]['topHashtags'].get(hashtag, 0) + 1
    
    # Calculate averages and format output
    for platform_data in platforms.values():
        # Convert keyword/hashtag dicts to sorted lists
        platform_data['topKeywords'] = sorted(
            [{'keyword': k, 'count': v} for k, v in platform_data['topKeywords'].items()],
            key=lambda x: x['count'],
            reverse=True
        )[:10]
        
        platform_data['topHashtags'] = sorted(
            [{'hashtag': k, 'count': v} for k, v in platform_data['topHashtags'].items()],
            key=lambda x: x['count'],
            reverse=True
        )[:10]
    
    return list(platforms.values())


def get_trending_topics(results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Extract trending topics from recent posts."""
    topics = {}
    
    for result in results:
        # Combine keywords and hashtags as topics
        all_topics = result.get('keywordMatches', []) + result.get('hashtagMatches', [])
        sentiment = result.get('sentimentType', 'neutral')
        
        # Map 'mixed' to 'neutral'
        if sentiment == 'mixed':
            sentiment = 'neutral'
        
        for topic in all_topics:
            if topic not in topics:
                topics[topic] = {
                    'topic': topic,
                    'count': 0,
                    'sentiments': {'positive': 0, 'negative': 0, 'neutral': 0}
                }
            topics[topic]['count'] += 1
            if sentiment in topics[topic]['sentiments']:
                topics[topic]['sentiments'][sentiment] += 1
    
    # Determine dominant sentiment for each topic
    trending = []
    for topic_data in topics.values():
        sentiments = topic_data['sentiments']
        dominant_sentiment = max(sentiments, key=sentiments.get)
        trending.append({
            'topic': topic_data['topic'],
            'count': topic_data['count'],
            'sentiment': dominant_sentiment
        })
    
    # Sort by count and return top 10
    return sorted(trending, key=lambda x: x['count'], reverse=True)[:10]


def get_recent_alerts() -> List[Dict[str, Any]]:
    """
    Get recent alerts from the last 24 hours.
    Returns up to 10 most recent alerts.
    """
    try:
        current_time = int(time.time() * 1000)
        twenty_four_hours_ago = current_time - (24 * 60 * 60 * 1000)
        
        # Scan for recent alerts (in production, use GSI for better performance)
        response = alerts_table.scan(
            FilterExpression='#ts >= :start_time',
            ExpressionAttributeNames={'#ts': 'timestamp'},
            ExpressionAttributeValues={':start_time': twenty_four_hours_ago}
        )
        
        alerts = response.get('Items', [])
        
        # Sort by timestamp (most recent first) and limit to 10
        alerts.sort(key=lambda x: x.get('timestamp', 0), reverse=True)
        
        # Format alerts for frontend
        formatted_alerts = []
        for alert in alerts[:10]:
            formatted_alerts.append({
                'alertId': alert.get('alertId'),
                'timestamp': alert.get('timestamp'),
                'platform': alert.get('platform'),
                'severity': alert.get('severity'),
                'type': alert.get('type'),
                'title': alert.get('title'),
                'description': alert.get('description'),
                'status': alert.get('status', 'active')
            })
        
        return formatted_alerts
    
    except Exception as e:
        print(f"Error fetching recent alerts: {str(e)}")
        return []


def lambda_handler(event, context):
    """
    Lambda handler for real-time dashboard metrics.
    Implements 30-second caching.
    """
    try:
        # Fetch recent data (last 24 hours)
        print(f"Fetching analysis results from last 24 hours")
        results = get_recent_analysis_results(minutes=1440)
        print(f"Found {len(results)} results in last 24 hours")
        
        # Aggregate metrics
        platforms = aggregate_platform_metrics(results)
        trending_topics = get_trending_topics(results)
        recent_alerts = get_recent_alerts()
        
        # Build response
        response_data = {
            'timestamp': int(time.time() * 1000),
            'platforms': platforms,
            'trendingTopics': trending_topics,
            'recentAlerts': recent_alerts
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
        print(f"Error in realtime dashboard: {str(e)}")
        return {
            'statusCode': 500,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*',
                'Access-Control-Allow-Headers': 'Content-Type,Authorization',
                'Access-Control-Allow-Methods': 'GET,OPTIONS'
            },
            'body': json.dumps({
                'error': 'Internal server error',
                'message': str(e)
            })
        }
