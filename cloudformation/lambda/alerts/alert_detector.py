"""
Alert Detection Lambda Function

Triggered by DynamoDB Stream from AnalysisResults table.
Detects negative sentiment spikes and generates alerts.
"""

import json
import os
import time
from decimal import Decimal
from typing import Dict, List, Any, Optional
import boto3
from boto3.dynamodb.conditions import Key, Attr

# Initialize AWS clients
dynamodb = boto3.resource('dynamodb')
alerts_table = dynamodb.Table(os.environ['ALERTS_TABLE'])
alert_config_table = dynamodb.Table(os.environ['ALERT_CONFIG_TABLE'])
analysis_results_table = dynamodb.Table(os.environ['ANALYSIS_RESULTS_TABLE'])

# SNS topic ARNs
ALERTS_TOPIC = os.environ['ALERTS_TOPIC']
OUTAGE_ALERTS_TOPIC = os.environ.get('OUTAGE_ALERTS_TOPIC', ALERTS_TOPIC)

# Default thresholds (can be overridden by config)
DEFAULT_THRESHOLDS = {
    'minimum_posts': 2,  # Minimum posts to trigger alert
    'time_window_minutes': 120,  # Time window for analysis
    'negative_threshold': 30,  # % negative sentiment to trigger alert
    'high_severity_threshold': 50,  # % negative for high severity
    'medium_severity_threshold': 30,  # % negative for medium severity
}


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:
    """
    Process alerts detection.
    
    Invoked by Step Functions to check for alert conditions.
    
    Event structure:
    {
        "action": "check_pending",
        "outagesDetected": {
            "reddit": true,
            "twitter": true
        }
    }
    """
    action = event.get('action')
    
    if action == 'check_pending':
        # Get outages detected from analysis step
        outages_detected = event.get('outagesDetected', {})
        # Query for recent analysis results and check for alerts
        return check_pending_alerts(outages_detected)
    
    # Invalid action
    return {
        'statusCode': 400,
        'error': f'Invalid action: {action}. Expected "check_pending"'
    }


def check_pending_alerts(outages_detected: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Query recent analysis results and check for alert conditions.
    Triggers alerts for:
    1. Outage detection (immediate, overrides config) - if outagesDetected flag is set
    2. Negative sentiment exceeding threshold
    
    Args:
        outages_detected: Dict mapping platform to outage data {'count': int, 'posts': []}
    """
    if outages_detected is None:
        outages_detected = {}
    
    try:
        # Get thresholds
        thresholds = get_alert_thresholds()
        time_window_ms = thresholds['time_window_minutes'] * 60 * 1000
        current_time = int(time.time() * 1000)
        window_start = current_time - time_window_ms
        
        alerts_generated = 0
        
        # Check each platform for alert conditions
        for platform in ['twitter', 'reddit', 'linkedin']:
            # First, check if outage was detected for this platform
            if platform in outages_detected:
                outage_data = outages_detected[platform]
                outage_count = outage_data.get('count', 1)
                outage_post_details = outage_data.get('posts', [])
                outage_alert = create_outage_alert(platform, current_time, outage_count, outage_post_details)
                if outage_alert and not is_duplicate_alert(outage_alert):
                    create_alert(outage_alert)
                    alerts_generated += 1
                    post_ids = [p.get('postId', '') for p in outage_post_details]
                    print(f"Outage alert generated: {outage_alert['alertId']} ({outage_count} posts: {', '.join(post_ids)})")
                else:
                    print(f"Duplicate outage alert suppressed for {platform}")
            
            # Then check for negative sentiment threshold
            # Get recent sentiment metrics
            recent_metrics = get_recent_sentiment_metrics(platform, window_start, current_time)
            
            # Check if we have enough data
            if recent_metrics['total_posts'] < thresholds['minimum_posts']:
                print(f"Not enough posts for {platform}: {recent_metrics['total_posts']}")
                continue
            
            # Calculate sentiment percentages
            negative_percentage = (recent_metrics['negative_count'] / recent_metrics['total_posts']) * 100
            
            # Check if negative sentiment exceeds threshold
            if negative_percentage < thresholds['negative_threshold']:
                print(f"Negative sentiment for {platform} below threshold: {negative_percentage}% (threshold: {thresholds['negative_threshold']}%)")
                continue
            
            print(f"Alert condition met for {platform}: {negative_percentage}% negative sentiment (threshold: {thresholds['negative_threshold']}%)")
            
            # Determine severity based on how far above threshold
            severity = classify_severity(negative_percentage, thresholds)
            
            # Create alert object
            alert = {
                'alertId': f"{platform}#brand#{current_time}",
                'timestamp': current_time,
                'platform': platform,
                'issueType': 'brand',
                'severity': severity,
                'sentimentMetrics': {
                    'current': {
                        'positive': recent_metrics['positive_count'],
                        'negative': recent_metrics['negative_count'],
                        'neutral': recent_metrics['neutral_count'],
                        'total': recent_metrics['total_posts'],
                        'negative_percentage': Decimal(str(round(negative_percentage, 2)))
                    }
                },
                'status': 'new',
                'notes': []
            }
            
            # Check deduplication before creating alert
            if not is_duplicate_alert(alert):
                create_alert(alert)
                alerts_generated += 1
                print(f"Alert generated: {alert['alertId']}")
            else:
                print(f"Duplicate alert suppressed for {platform}")
        
        return {
            'statusCode': 200,
            'alertsGenerated': alerts_generated,
            'message': f'Generated {alerts_generated} alerts'
        }
        
    except Exception as e:
        print(f"Error in check_pending_alerts: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e)
        }


def check_for_alert(analysis_result: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """
    Check if the analysis result should trigger an alert.
    
    Returns alert dict if alert should be generated, None otherwise.
    """
    # Extract data from DynamoDB format
    platform_source_id = analysis_result['platformSourceId']['S']
    platform = platform_source_id.split('#')[0]
    timestamp = int(analysis_result['timestamp']['N'])
    
    sentiment_type = analysis_result['sentiment']['M']['type']['S']
    
    # Only check negative sentiment
    if sentiment_type != 'negative':
        return None
    
    # Get thresholds from config
    thresholds = get_alert_thresholds()
    
    # Get recent sentiment metrics for this platform
    time_window_ms = thresholds['time_window_minutes'] * 60 * 1000
    current_time = int(time.time() * 1000)
    window_start = current_time - time_window_ms
    
    # Query recent analysis results
    recent_metrics = get_recent_sentiment_metrics(platform, window_start, current_time)
    
    # Check if we have enough data
    if recent_metrics['total_posts'] < thresholds['minimum_posts']:
        return None
    
    # Calculate sentiment percentages
    negative_percentage = (recent_metrics['negative_count'] / recent_metrics['total_posts']) * 100
    
    # Check if negative sentiment exceeds threshold
    if negative_percentage < thresholds['medium_severity_threshold']:
        return None
    
    # Get historical baseline for comparison
    baseline_metrics = get_baseline_sentiment_metrics(platform, window_start)
    
    # Calculate spike percentage
    if baseline_metrics['total_posts'] > 0:
        baseline_negative_pct = (baseline_metrics['negative_count'] / baseline_metrics['total_posts']) * 100
        spike_percentage = negative_percentage - baseline_negative_pct
        
        # Check if spike is significant
        if spike_percentage < thresholds['negative_spike_percentage']:
            return None
    
    # Determine severity
    severity = classify_severity(negative_percentage, thresholds)
    
    # Extract issue type from analysis result
    issue_type = 'brand'  # default
    if 'issueClassification' in analysis_result:
        issue_class = analysis_result['issueClassification']['M']
        if 'type' in issue_class:
            issue_type = issue_class['type']['S']
    
    # Get sample posts
    sample_posts = get_sample_posts(platform, window_start, current_time, limit=5)
    
    # Create alert object
    alert = {
        'alertId': f"{platform}#{issue_type}#{current_time}",
        'timestamp': current_time,
        'platform': platform,
        'issueType': issue_type,
        'severity': severity,
        'sentimentMetrics': {
            'current': {
                'positive': recent_metrics['positive_count'],
                'negative': recent_metrics['negative_count'],
                'neutral': recent_metrics['neutral_count'],
                'total': recent_metrics['total_posts'],
                'negative_percentage': round(negative_percentage, 2)
            },
            'baseline': {
                'positive': baseline_metrics['positive_count'],
                'negative': baseline_metrics['negative_count'],
                'neutral': baseline_metrics['neutral_count'],
                'total': baseline_metrics['total_posts'],
                'negative_percentage': round(baseline_negative_pct, 2) if baseline_metrics['total_posts'] > 0 else 0
            }
        },
        'samplePosts': sample_posts,
        'status': 'new',
        'notes': []
    }
    
    return alert


def create_outage_alert(platform: str, current_time: int, outage_count: int = 1, post_details: list = None) -> Dict[str, Any]:
    """
    Create an outage alert for the given platform.
    Called when the analysis step detects an outage classification.
    
    Args:
        platform: Platform name (twitter, reddit, linkedin)
        current_time: Current timestamp in milliseconds
        outage_count: Number of outage posts detected
        post_details: List of post detail dicts with full information (content, author, url, etc.)
        
    Returns:
        Alert object
    """
    if post_details is None:
        post_details = []
    
    # Use the post details directly from the analysis orchestrator
    triggering_posts = []
    print(f"Creating outage alert with {len(post_details)} posts")
    for post in post_details:
        triggering_post = {
            'postId': post.get('postId', ''),
            'commentId': post.get('commentId', ''),
            'content': post.get('content', ''),
            'timestamp': post.get('timestamp', 0),
            'author': post.get('author', ''),
            'url': post.get('url', ''),
            'sentiment_score': Decimal(str(post.get('sentiment_score', 0))),
            'keywordMatches': post.get('keywordMatches', [])
        }
        print(f"Adding post {post.get('postId')} with URL: {post.get('url', 'NO URL')} and keywords: {post.get('keywordMatches', [])}")
        triggering_posts.append(triggering_post)
    
    alert = {
        'alertId': f"{platform}#outage#{current_time}",
        'timestamp': current_time,
        'platform': platform,
        'issueType': 'outage',
        'severity': 'high',  # Outages are always high severity
        'sentimentMetrics': {
            'current': {
                'positive': 0,
                'negative': outage_count,
                'neutral': 0,
                'total': outage_count,
                'negative_percentage': Decimal('100.0')
            }
        },
        'triggeringPosts': triggering_posts,  # Full post details
        'status': 'new',
        'notes': []
    }
    
    return alert


def get_alert_thresholds() -> Dict[str, Any]:
    """Get alert thresholds from config table or use defaults."""
    try:
        # Scan for enabled configs
        response = alert_config_table.scan(
            FilterExpression='enabled = :enabled',
            ExpressionAttributeValues={':enabled': True}
        )
        
        items = response.get('Items', [])
        
        if not items:
            print("No enabled alert configs found, using defaults")
            return DEFAULT_THRESHOLDS
        
        if len(items) > 1:
            print(f"WARNING: Found {len(items)} enabled alert configs. Using the first one. Consider disabling unused configs.")
        
        config = items[0]
        print(f"Using alert config: {config.get('name', 'unnamed')} (ID: {config.get('configId', 'unknown')})")
        
        # Map frontend field names to Lambda field names
        threshold = config.get('threshold', {})
        
        negative_threshold = threshold.get('negativeSentimentPercentage', DEFAULT_THRESHOLDS['negative_threshold'])
        
        return {
            'minimum_posts': threshold.get('minimumPosts', DEFAULT_THRESHOLDS['minimum_posts']),
            'time_window_minutes': threshold.get('timeWindowMinutes', DEFAULT_THRESHOLDS['time_window_minutes']),
            'negative_threshold': negative_threshold,  # Main threshold for triggering alerts
            'high_severity_threshold': 50,  # Fixed threshold for high severity classification
            'medium_severity_threshold': 30,  # Fixed threshold for medium severity classification
        }
    except Exception as e:
        print(f"Error loading alert config, using defaults: {str(e)}")
    
    return DEFAULT_THRESHOLDS


def get_recent_sentiment_metrics(platform: str, start_time: int, end_time: int) -> Dict[str, int]:
    """Get sentiment metrics for recent time window, including all posts regardless of issueType."""
    metrics = {
        'positive_count': 0,
        'negative_count': 0,
        'neutral_count': 0,
        'total_posts': 0
    }
    
    try:
        # Query using GSI for sentiment type
        for sentiment_type in ['positive', 'negative', 'neutral']:
            response = analysis_results_table.query(
                IndexName='sentimentType-timestamp-index',
                KeyConditionExpression=Key('sentimentType').eq(sentiment_type) & Key('timestamp').between(start_time, end_time),
                ProjectionExpression='platform, #ts',
                ExpressionAttributeNames={'#ts': 'timestamp'}
            )
            
            # Filter by platform only — include all posts regardless of issueType
            # (sentiment threshold alerts should detect general negative spikes across all content)
            platform_count = sum(1 for item in response.get('Items', []) 
                               if item.get('platform') == platform)
            metrics[f'{sentiment_type}_count'] = platform_count
            metrics['total_posts'] += platform_count
    
    except Exception as e:
        print(f"Error querying recent metrics: {str(e)}")
    
    return metrics


def classify_severity(negative_percentage: float, thresholds: Dict[str, Any]) -> str:
    """Classify alert severity based on negative sentiment percentage."""
    if negative_percentage >= thresholds['high_severity_threshold']:
        return 'high'
    elif negative_percentage >= thresholds['medium_severity_threshold']:
        return 'medium'
    else:
        return 'low'


def is_duplicate_alert(alert: Dict[str, Any]) -> bool:
    """
    Check if a similar alert was generated recently (within 1 hour).
    Implements deduplication logic.
    """
    platform = alert['platform']
    issue_type = alert['issueType']
    current_time = alert['timestamp']
    
    # Check for alerts in the last hour
    one_hour_ago = current_time - (60 * 60 * 1000)
    
    try:
        # Query alerts by platform
        response = alerts_table.query(
            IndexName='platform-timestamp-index',
            KeyConditionExpression=Key('platform').eq(platform) & Key('timestamp').between(one_hour_ago, current_time)
        )
        
        # Check if any alert matches the issue type
        for item in response.get('Items', []):
            if item.get('issueType') == issue_type:
                return True
    
    except Exception as e:
        print(f"Error checking for duplicate alerts: {str(e)}")
        # If error, allow alert to be created (fail open)
        return False
    
    return False




def create_alert(alert: Dict[str, Any]) -> None:
    """Create alert in DynamoDB and publish to SNS topic with formatted message."""
    try:
        # Store alert in DynamoDB
        alerts_table.put_item(Item=alert)
        
        # Route outage alerts to dedicated topic, everything else to general topic
        sns_client = boto3.client('sns')
        topic_arn = OUTAGE_ALERTS_TOPIC if alert.get('issueType') == 'outage' else ALERTS_TOPIC
        
        # Format the message
        message = format_alert_message(alert)
        subject = format_alert_subject(alert)
        
        sns_client.publish(
            TopicArn=topic_arn,
            Subject=subject,
            Message=message
        )
        print(f"Published formatted alert to SNS topic: {topic_arn}")
    
    except Exception as e:
        print(f"Error creating alert: {str(e)}")
        raise


def format_alert_subject(alert: Dict[str, Any]) -> str:
    """Format alert subject line."""
    severity = alert.get('severity', 'low').upper()
    platform = alert.get('platform', 'Unknown').title()
    issue_type = alert.get('issueType', 'unknown').title()
    
    return f"[{severity}] {platform} - {issue_type} Alert"


def format_alert_message(alert: Dict[str, Any]) -> str:
    """Format detailed alert message."""
    platform = alert.get('platform', 'Unknown').title()
    issue_type = alert.get('issueType', 'unknown').title()
    severity = alert.get('severity', 'low').upper()
    timestamp = alert.get('timestamp', 0)
    
    # Get sentiment metrics
    metrics = alert.get('sentimentMetrics', {})
    current = metrics.get('current', {})
    baseline = metrics.get('baseline', {})
    
    # Format message
    message_parts = [
        f"SENTIMENT ALERT - {severity} PRIORITY",
        f"=" * 50,
        f"",
        f"Platform: {platform}",
        f"Issue Type: {issue_type}",
        f"Severity: {severity}",
        f"Timestamp: {format_timestamp(timestamp)}",
        f"",
        f"CURRENT SENTIMENT METRICS:",
        f"  Total Posts: {current.get('total', 0)}",
        f"  Negative: {current.get('negative', 0)} ({current.get('negative_percentage', 0):.1f}%)",
        f"  Neutral: {current.get('neutral', 0)}",
        f"  Positive: {current.get('positive', 0)}",
        f"",
    ]
    
    # Add baseline if available
    if baseline.get('total', 0) > 0:
        message_parts.extend([
            f"BASELINE COMPARISON:",
            f"  Total Posts: {baseline.get('total', 0)}",
            f"  Negative: {baseline.get('negative', 0)} ({baseline.get('negative_percentage', 0):.1f}%)",
            f"  Neutral: {baseline.get('neutral', 0)}",
            f"  Positive: {baseline.get('positive', 0)}",
            f"",
        ])
    
    # Add triggering posts (for outage alerts)
    triggering_posts = alert.get('triggeringPosts', [])
    if triggering_posts:
        message_parts.append("TRIGGERING POSTS/COMMENTS:")
        for i, post in enumerate(triggering_posts, 1):
            message_parts.append(f"")
            message_parts.append(f"  {i}. {post.get('author', 'Unknown')}")
            content = post.get('content', '')
            if len(content) > 150:
                content = content[:150] + "..."
            message_parts.append(f"     {content}")
            if post.get('url'):
                message_parts.append(f"     Link: {post['url']}")
            # Show keyword matches if available
            if post.get('keywordMatches'):
                message_parts.append(f"     Keywords: {', '.join(post['keywordMatches'])}")
        message_parts.append(f"")
    
    # Add sample posts (for non-outage alerts or additional context)
    sample_posts = alert.get('samplePosts', [])
    if sample_posts and not triggering_posts:
        message_parts.append("SAMPLE POSTS:")
        for i, post in enumerate(sample_posts[:3], 1):
            message_parts.append(f"")
            message_parts.append(f"  {i}. {post.get('author', 'Unknown')}")
            content = post.get('content', '')
            if len(content) > 150:
                content = content[:150] + "..."
            message_parts.append(f"     {content}")
            if post.get('url'):
                message_parts.append(f"     URL: {post['url']}")
        message_parts.append(f"")
    
    # Add recommended actions
    message_parts.extend([
        f"RECOMMENDED ACTIONS:",
        f"  1. Review the posts/comments for context",
        f"  2. Check the dashboard for detailed metrics",
        f"  3. Investigate the root cause",
        f"  4. Prepare response if needed",
        f"",
        f"Alert ID: {alert.get('alertId', 'unknown')}",
    ])
    
    return "\n".join(message_parts)


def format_timestamp(timestamp_ms: int) -> str:
    """Format timestamp in human-readable format."""
    from datetime import datetime
    dt = datetime.fromtimestamp(timestamp_ms / 1000)
    return dt.strftime('%Y-%m-%d %H:%M:%S UTC')


def decimal_default(obj):
    """JSON serializer for Decimal objects."""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")
