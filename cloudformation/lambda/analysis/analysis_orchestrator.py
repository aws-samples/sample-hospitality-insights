"""
Sentiment Analysis Orchestrator
Coordinates sentiment analysis, issue classification, and keyword matching
Triggered by DynamoDB Stream from RawPosts table
"""
import json
import boto3
import os
import time
from decimal import Decimal
from typing import Dict, Any, List, Optional
from sentiment_analyzer import analyze_sentiment
from issue_classifier import classify_issue
from keyword_matcher import match_keywords_and_hashtags

dynamodb = boto3.resource('dynamodb')

def decimal_default(obj):
    """JSON serializer for Decimal objects"""
    if isinstance(obj, Decimal):
        return float(obj)
    raise TypeError


def store_analysis_result(post: Dict[str, Any], analysis: Dict[str, Any]):
    """
    Store analysis result in DynamoDB
    
    Args:
        post: Original post data
        analysis: Analysis results (sentiment, classification, matches)
    """
    try:
        table_name = os.environ.get('ANALYSIS_RESULTS_TABLE')
        if not table_name:
            print("ANALYSIS_RESULTS_TABLE environment variable not set")
            return
        
        table = dynamodb.Table(table_name)
        
        # Calculate TTL (90 days from now)
        ttl = int(time.time()) + (90 * 24 * 60 * 60)
        
        # Prepare item with flattened structure
        # Use commentId if present, otherwise use postId
        unique_id = post.get('commentId', post['postId'])
        
        item = {
            'platformSourceId': f"{post['platform']}#{post['sourceId']}",
            'timestampPostId': f"{post['timestamp']}#{unique_id}",
            'platform': post['platform'],
            'sourceId': post['sourceId'],
            'postId': post['postId'],
            'timestamp': post['timestamp'],
            'content': post.get('content', ''),
            'author': post.get('author', ''),
            'url': post.get('url', ''),
            'sentimentType': analysis['sentiment']['type'],
            'sentimentScore': Decimal(str(analysis['sentiment']['score'])),
            'sentimentScorePositive': Decimal(str(analysis['sentiment']['scores']['positive'])),
            'sentimentScoreNegative': Decimal(str(analysis['sentiment']['scores']['negative'])),
            'sentimentScoreNeutral': Decimal(str(analysis['sentiment']['scores']['neutral'])),
            'sentimentScoreMixed': Decimal(str(analysis['sentiment']['scores']['mixed'])),
            'issueType': analysis['issueClassification']['type'],
            'issueScore': Decimal(str(analysis['issueClassification']['score'])),
            'keywordMatches': analysis.get('keywordMatches', []),
            'hashtagMatches': analysis.get('hashtagMatches', []),
            'brandMatches': analysis.get('brandMatches', []),
            'ttl': ttl,
            'analyzedAt': int(time.time())
        }
        
        # Add commentId if present
        if 'commentId' in post:
            item['commentId'] = post['commentId']
        
        # Store in DynamoDB
        table.put_item(Item=item)
        print(f"Stored analysis result for {unique_id}")
        
    except Exception as e:
        print(f"Error storing analysis result: {str(e)}")
        raise


def process_post(post_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Process a single post through the analysis pipeline
    
    Args:
        post_data: Post data from DynamoDB Stream
        
    Returns:
        Complete analysis results
    """
    try:
        # Extract post information
        post = {
            'platform': post_data.get('platform', {}).get('S', ''),
            'sourceId': post_data.get('sourceId', {}).get('S', ''),
            'postId': post_data.get('postId', {}).get('S', ''),
            'timestamp': int(post_data.get('timestamp', {}).get('N', 0)),
            'content': post_data.get('content', {}).get('S', ''),
            'author': post_data.get('author', {}).get('S', ''),
            'url': post_data.get('url', {}).get('S', '')
        }
        
        print(f"Processing post {post['postId']} from {post['platform']}")
        
        # Step 1: Sentiment Analysis (AWS Comprehend)
        sentiment_result = analyze_sentiment(post['content'])
        
        # Step 2: Issue Classification and Spam Detection (Amazon Bedrock)
        issue_classification = classify_issue(
            post['content'],
            sentiment_result['sentiment']['type'],
            post.get('author', '')
        )
        
        # Step 3: Keyword/Hashtag Matching
        matches = match_keywords_and_hashtags(post['content'])
        
        # Combine results
        analysis = {
            'sentiment': sentiment_result['sentiment'],
            'emotions': sentiment_result['emotions'],
            'issueClassification': issue_classification,
            'keywordMatches': matches.get('keywordMatches', []),
            'hashtagMatches': matches.get('hashtagMatches', []),
            'brandMatches': matches.get('brandMatches', [])
        }
        
        # Store results
        store_analysis_result(post, analysis)
        
        return {
            'postId': post['postId'],
            'status': 'success',
            'analysis': analysis
        }
        
    except Exception as e:
        print(f"Error processing post: {str(e)}")
        return {
            'postId': post_data.get('postId', {}).get('S', 'unknown'),
            'status': 'error',
            'error': str(e)
        }


def lambda_handler(event, context):
    """
    Lambda handler for sentiment analysis orchestration.
    
    Supports two modes:
    1. Step Functions invocation - queries for pending posts and analyzes them
    2. Legacy DynamoDB Stream - processes stream records (deprecated)
    
    Event structure for Step Functions:
    {
        "action": "analyze_pending"
    }
    """
    # Check if this is a Step Functions invocation
    action = event.get('action')
    
    if action == 'analyze_pending':
        # Query for pending posts and analyze them
        return analyze_pending_posts()
    
    # Legacy DynamoDB Stream mode
    print(f"Received {len(event.get('Records', []))} records from DynamoDB Stream")
    
    results = []
    errors = []
    
    for record in event.get('Records', []):
        # Only process INSERT events
        if record['eventName'] != 'INSERT':
            print(f"Skipping {record['eventName']} event")
            continue
        
        try:
            post_data = record['dynamodb']['NewImage']
            result = process_post(post_data)
            
            if result['status'] == 'success':
                results.append(result)
            else:
                errors.append(result)
                
        except Exception as e:
            print(f"Error processing record: {str(e)}")
            errors.append({
                'postId': 'unknown',
                'status': 'error',
                'error': str(e)
            })
    
    print(f"Processed {len(results)} posts successfully, {len(errors)} errors")
    
    return {
        'statusCode': 200,
        'body': json.dumps({
            'processed': len(results),
            'errors': len(errors),
            'results': results
        }, default=decimal_default)
    }


def analyze_pending_posts() -> Dict[str, Any]:
    """
    Query RawPosts table for posts with status='pending_analysis' and analyze them.
    Processes all pending posts with full pagination support.
    Deduplicates by URL to avoid analyzing the same post multiple times.
    """
    try:
        raw_posts_table_name = os.environ.get('RAW_POSTS_TABLE')
        analysis_results_table_name = os.environ.get('ANALYSIS_RESULTS_TABLE')
        
        if not raw_posts_table_name or not analysis_results_table_name:
            return {
                'statusCode': 500,
                'error': 'Required environment variables not set'
            }
        
        raw_posts_table = dynamodb.Table(raw_posts_table_name)
        analysis_results_table = dynamodb.Table(analysis_results_table_name)
        
        results = []
        errors = []
        skipped_duplicates = 0
        
        # Scan for pending posts with pagination
        scan_kwargs = {
            'FilterExpression': '#status = :status',
            'ExpressionAttributeNames': {'#status': 'status'},
            'ExpressionAttributeValues': {':status': 'pending_analysis'}
        }
        
        # Process all pages
        while True:
            response = raw_posts_table.scan(**scan_kwargs)
            pending_posts = response.get('Items', [])
            
            print(f"Processing batch of {len(pending_posts)} pending posts")
            
            for post in pending_posts:
                try:
                    post_id = post.get('postId', '')
                    comment_id = post.get('commentId', '')
                    content = post.get('content', '')
                    author = post.get('author', '')
                    
                    # Deduplication logic:
                    # - If commentId exists, check for duplicates by commentId
                    # - If no commentId, check for duplicates by postId
                    # This ensures posts and comments are treated separately
                    
                    duplicate_found = False
                    
                    if comment_id:
                        # This is a comment - check by commentId
                        duplicate_check = analysis_results_table.scan(
                            FilterExpression='commentId = :cid',
                            ExpressionAttributeValues={':cid': comment_id},
                            Limit=1
                        )
                        if duplicate_check.get('Items'):
                            duplicate_found = True
                            print(f"Duplicate comment found, skipping: {comment_id}")
                    else:
                        # This is a post - check by postId
                        duplicate_check = analysis_results_table.scan(
                            FilterExpression='postId = :pid AND attribute_not_exists(commentId)',
                            ExpressionAttributeValues={':pid': post_id},
                            Limit=1
                        )
                        if duplicate_check.get('Items'):
                            duplicate_found = True
                            print(f"Duplicate post found, skipping: {post_id}")
                    
                    if duplicate_found:
                        # Mark as analyzed to avoid reprocessing
                        raw_posts_table.update_item(
                            Key={
                                'platformSourceId': post['platformSourceId'],
                                'timestampPostId': post['timestampPostId']
                            },
                            UpdateExpression='SET #status = :status',
                            ExpressionAttributeNames={'#status': 'status'},
                            ExpressionAttributeValues={':status': 'analyzed'}
                        )
                        skipped_duplicates += 1
                        continue
                    
                    # Analyze the post
                    sentiment_result = analyze_sentiment(post.get('content', ''))
                    
                    # Combined issue classification and spam/bot detection
                    issue_classification = classify_issue(
                        post.get('content', ''),
                        sentiment_result['sentiment']['type'],
                        post.get('author', '')
                    )
                    
                    # Check if post should be filtered (spam/bot/inappropriate)
                    content_quality = issue_classification.get('contentQuality', 'CLEAN')
                    if content_quality != 'CLEAN':
                        # Mark as filtered and skip
                        filter_reason = issue_classification.get('filterReason', 'Filtered content')
                        print(f"Filtering post {post_id}: {content_quality} - {filter_reason}")
                        raw_posts_table.update_item(
                            Key={
                                'platformSourceId': post['platformSourceId'],
                                'timestampPostId': post['timestampPostId']
                            },
                            UpdateExpression='SET #status = :status, filterReason = :reason, filterType = :type',
                            ExpressionAttributeNames={'#status': 'status'},
                            ExpressionAttributeValues={
                                ':status': 'filtered',
                                ':reason': filter_reason,
                                ':type': content_quality
                            }
                        )
                        skipped_duplicates += 1  # Count as skipped
                        continue
                    
                    matches = match_keywords_and_hashtags(post.get('content', ''))
                    
                    analysis = {
                        'sentiment': sentiment_result['sentiment'],
                        'issueClassification': issue_classification,
                        'keywordMatches': matches.get('keywordMatches', []),
                        'hashtagMatches': matches.get('hashtagMatches', []),
                        'brandMatches': matches.get('brandMatches', [])
                    }
                    
                    # Store analysis result
                    store_analysis_result(post, analysis)
                    
                    # Update post status to 'analyzed'
                    raw_posts_table.update_item(
                        Key={
                            'platformSourceId': post['platformSourceId'],
                            'timestampPostId': post['timestampPostId']
                        },
                        UpdateExpression='SET #status = :status',
                        ExpressionAttributeNames={'#status': 'status'},
                        ExpressionAttributeValues={':status': 'analyzed'}
                    )
                    
                    results.append({
                        'postId': post['postId'],
                        'platform': post['platform'],
                        'content': post.get('content', ''),
                        'author': post.get('author', ''),
                        'url': post.get('url', ''),
                        'timestamp': post.get('timestamp', 0),
                        'commentId': post.get('commentId', ''),
                        'status': 'success',
                        'analysis': analysis
                    })
                    
                except Exception as e:
                    print(f"Error analyzing post {post.get('postId')}: {str(e)}")
                    errors.append({
                        'postId': post.get('postId', 'unknown'),
                        'error': str(e)
                    })
            
            # Check if there are more pages
            if 'LastEvaluatedKey' not in response:
                break
            
            scan_kwargs['ExclusiveStartKey'] = response['LastEvaluatedKey']
        
        # Check if any outages were detected by examining the analysis results
        outages_detected = {}
        for result in results:
            if result.get('status') == 'success':
                issue_type = result.get('analysis', {}).get('issueClassification', {}).get('type')
                keyword_matches = result.get('analysis', {}).get('keywordMatches', [])
                
                # Outage must have both: classified as outage AND have keyword matches
                if issue_type == 'outage' and len(keyword_matches) > 0:
                    platform = result.get('platform')
                    if platform:
                        if platform not in outages_detected:
                            outages_detected[platform] = {'count': 0, 'posts': []}
                        outages_detected[platform]['count'] += 1
                        # Include full post details for the alert
                        post_detail = {
                            'postId': result.get('postId'),
                            'content': result.get('content'),
                            'author': result.get('author'),
                            'url': result.get('url'),
                            'timestamp': result.get('timestamp'),
                            'commentId': result.get('commentId'),
                            'sentiment_score': result.get('analysis', {}).get('sentiment', {}).get('score', 0),
                            'keywordMatches': keyword_matches
                        }
                        outages_detected[platform]['posts'].append(post_detail)
                        print(f"Outage detected for post {result.get('postId')} on platform {platform} with keywords: {keyword_matches}")
        
        print(f"Analyzed {len(results)} posts successfully, {len(errors)} errors, {skipped_duplicates} duplicates skipped")
        if outages_detected:
            for platform, data in outages_detected.items():
                print(f"Outages detected for {platform}: {data['count']} posts")
        
        return {
            'statusCode': 200,
            'processed': len(results),
            'errors': len(errors),
            'duplicatesSkipped': skipped_duplicates,
            'hasMore': False,
            'outagesDetected': outages_detected,
            'results': results
        }
        
    except Exception as e:
        print(f"Error in analyze_pending_posts: {str(e)}")
        return {
            'statusCode': 500,
            'error': str(e),
            'hasMore': False
        }
