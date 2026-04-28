"""
Reddit scraper Lambda for collecting posts and comments.

Currently uses ScrapingBee as a web proxy to fetch Reddit's public JSON
endpoints. This is included for demo purposes only.

RECOMMENDED: Request official Reddit API access via
https://www.reddit.com/prefs/apps and use OAuth2 with a registered "script"
or "web app" application. The official API provides higher rate limits,
structured JSON responses, and won't get blocked. Always ensure your approach 
complies with Reddit's Terms of Service and API usage
policies.

Includes incremental comment scraping to reduce API calls.
"""
import json
import os
import uuid
import urllib.parse
import urllib.request
from datetime import datetime, UTC
from typing import Dict, Any, List
import boto3
from botocore.exceptions import ClientError

dynamodb = boto3.resource('dynamodb')
secretsmanager = boto3.client('secretsmanager')

_project = os.environ.get('PROJECT_NAME', 'hospitality-insights')
_env = os.environ.get('ENVIRONMENT', 'prod')
raw_posts_table = dynamodb.Table(
    os.environ.get('RAW_POSTS_TABLE', f'{_project}-raw-posts-{_env}')
)
sources_table = dynamodb.Table(
    os.environ.get('SOURCES_TABLE', f'{_project}-sources-{_env}')
)

# Only scrape comments for posts newer than this many days
COMMENT_SCRAPE_MAX_AGE_DAYS = int(os.environ.get('COMMENT_SCRAPE_MAX_AGE_DAYS', '3'))

def get_scrapingbee_api_key():
    """Get ScrapingBee API key from Secrets Manager."""
    try:
        project_name = os.environ.get('PROJECT_NAME', 'hospitality-insights')
        environment = os.environ.get('ENVIRONMENT', 'prod')
        secret_name = f"{project_name}/{environment}/scrapingbee-api-key"
        
        response = secretsmanager.get_secret_value(SecretId=secret_name)
        secret = json.loads(response['SecretString'])
        return secret['apiKey']
    except Exception as e:
        print(f"Error retrieving API key from Secrets Manager: {str(e)}")
        return os.environ.get("SCRAPINGBEE_API_KEY")


def current_timestamp_ms():
    return int(datetime.now(UTC).timestamp() * 1000)


def lambda_handler(event: Dict[str, Any], context: Any) -> Dict[str, Any]:

    try:
        now_ms = current_timestamp_ms()
        sources = event.get('sources', [])
        reddit_sources = [s for s in sources if s.get('platform') == 'reddit']

        if not reddit_sources:
            return {
                'statusCode': 200,
                'body': json.dumps({
                    'message': 'No Reddit sources to process',
                    'postsStored': 0
                })
            }

        total_stored = 0
        TIME_BUDGET_MS = 30000
        MAX_CONSECUTIVE_FAILURES = 3
        MAX_FAILURE_RATE = 0.7
        MIN_ATTEMPTS_FOR_RATE_CHECK = 5

        for source_config in reddit_sources:
            source_id = source_config.get('sourceId')
            subreddit = normalize_subreddit_name(
                source_config.get('subreddit', 'all')
            )

            if not source_id:
                continue

            print(f"Processing r/{subreddit}")

            posts = scrape_reddit_posts(subreddit)
            consecutive_comment_failures = 0
            comment_attempts = 0
            comment_failures = 0

            for post in posts:
                reddit_post_id = post.get('id', str(uuid.uuid4()))
                post_timestamp_ms = int(post.get('created_utc', 0) * 1000)

                if not post.get('content', '').strip() or post_timestamp_ms == 0:
                    print(f"Skipping post {reddit_post_id}: missing content or timestamp")
                    continue

                post_item = {
                    'platformSourceId': f"reddit#{source_id}",
                    'timestampPostId': f"{post_timestamp_ms}#reddit_{reddit_post_id}",
                    'postId': f"reddit_{reddit_post_id}",
                    'sourceId': source_id,
                    'platform': 'reddit',
                    'author': post.get('author', 'unknown'),
                    'content': post.get('content', ''),
                    'timestamp': post_timestamp_ms,
                    'url': post.get('url', ''),
                    'metadata': {
                        'subreddit': subreddit,
                        'upvotes': post.get('upvotes', 0),
                        'comments': post.get('comments', 0),
                        'reddit_id': reddit_post_id,
                        'latest_comment_ts': 0
                    },
                    'status': 'pending_analysis',
                    'createdAt': now_ms
                }

                try:
                    raw_posts_table.put_item(
                        Item=post_item,
                        ConditionExpression='attribute_not_exists(platformSourceId) AND attribute_not_exists(timestampPostId)'
                    )
                    total_stored += 1
                except ClientError as e:
                    if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
                        print(f"DynamoDB write error: {str(e)}")
                    else:
                        existing_post = raw_posts_table.get_item(
                            Key={
                                'platformSourceId': f"reddit#{source_id}",
                                'timestampPostId': f"{post_timestamp_ms}#reddit_{reddit_post_id}"
                            }
                        ).get('Item')
                        if existing_post:
                            post_item['metadata']['latest_comment_ts'] = existing_post['metadata'].get('latest_comment_ts', 0)

                post_age_days = (now_ms - post_timestamp_ms) / (1000 * 60 * 60 * 24)
                comment_count = post.get('comments', 0)

                remaining_ms = context.get_remaining_time_in_millis()
                if remaining_ms < TIME_BUDGET_MS:
                    print(f"Skipping remaining comments: only {remaining_ms}ms left")
                    break

                if consecutive_comment_failures >= MAX_CONSECUTIVE_FAILURES:
                    print(f"Skipping remaining comments: {consecutive_comment_failures} consecutive failures")
                    break

                if comment_attempts >= MIN_ATTEMPTS_FOR_RATE_CHECK:
                    failure_rate = comment_failures / comment_attempts
                    if failure_rate >= MAX_FAILURE_RATE:
                        print(f"Skipping remaining comments: failure rate {failure_rate:.0%} ({comment_failures}/{comment_attempts})")
                        break

                if post_age_days > COMMENT_SCRAPE_MAX_AGE_DAYS:
                    print(f"Skipping comments for post {reddit_post_id}: too old (age: {post_age_days:.1f} days, max: {COMMENT_SCRAPE_MAX_AGE_DAYS} days)")
                elif comment_count == 0:
                    print(f"Skipping comments for post {reddit_post_id}: no comments (count: {comment_count})")
                else:
                    comments, success = scrape_reddit_comments(subreddit, reddit_post_id)
                    comment_attempts += 1
                    if not success:
                        consecutive_comment_failures += 1
                        comment_failures += 1
                    else:
                        consecutive_comment_failures = 0

                    latest_ts = post_item['metadata'].get('latest_comment_ts', 0)
                    new_comments = [
                        c for c in comments
                        if int(c['created_utc'] * 1000) > latest_ts
                    ]

                    for comment in new_comments:
                        comment_id = comment.get("id")
                        comment_timestamp_ms = int(comment.get("created_utc", 0) * 1000)

                        if not comment.get('content', '').strip() or comment_timestamp_ms == 0:
                            print(f"Skipping comment {comment_id}: missing content or timestamp")
                            continue

                        comment_item = {
                            'platformSourceId': f"reddit#{source_id}",
                            'timestampPostId': f"{comment_timestamp_ms}#reddit_comment_{comment_id}",
                            'postId': f"reddit_comment_{comment_id}",
                            'commentId': comment_id,
                            'sourceId': source_id,
                            'platform': 'reddit',
                            'author': comment.get('author', 'unknown'),
                            'content': comment.get('content', ''),
                            'timestamp': comment_timestamp_ms,
                            'url': post.get('url', ''),
                            'metadata': {
                                'subreddit': subreddit,
                                'parent_post_id': reddit_post_id,
                                'upvotes': comment.get('upvotes', 0),
                                'reddit_comment_id': comment_id
                            },
                            'status': 'pending_analysis',
                            'createdAt': now_ms
                        }

                        try:
                            raw_posts_table.put_item(
                                Item=comment_item,
                                ConditionExpression='attribute_not_exists(platformSourceId) AND attribute_not_exists(timestampPostId)'
                            )
                            total_stored += 1
                            if comment_timestamp_ms > post_item['metadata'].get('latest_comment_ts', 0):
                                post_item['metadata']['latest_comment_ts'] = comment_timestamp_ms
                        except ClientError as e:
                            if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
                                print(f"DynamoDB comment write error: {str(e)}")

            print(f"r/{subreddit}: {total_stored} records stored, comment attempts: {comment_attempts}, failures: {comment_failures}")

        # Update lastScrapedAt for all processed sources
        for source_config in reddit_sources:
            update_last_scraped(source_config.get('sourceId'))

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': f'Successfully scraped {total_stored} records from {len(reddit_sources)} Reddit sources',
                'sourcesProcessed': len(reddit_sources),
                'recordsStored': total_stored
            })
        }
    except Exception as e:
        print(f"Lambda error: {str(e)}")
        return {
            'statusCode': 500,
            'body': json.dumps({'error': str(e)})
        }


def update_last_scraped(source_id: str) -> None:
    """Update lastScrapedAt timestamp on the source record if it exists."""
    if not source_id:
        return
    try:
        sources_table.update_item(
            Key={'sourceId': source_id},
            UpdateExpression='SET lastScrapedAt = :ts',
            ExpressionAttributeValues={':ts': current_timestamp_ms()},
            ConditionExpression='attribute_exists(sourceId)'
        )
    except ClientError as e:
        if e.response['Error']['Code'] != 'ConditionalCheckFailedException':
            print(f"Failed to update lastScrapedAt for {source_id}: {str(e)}")


def scrape_reddit_comments(subreddit: str, post_id: str) -> tuple[List[Dict[str, Any]], bool]:
    """Returns (comments, success). success=False indicates a server-side error."""
    try:
        reddit_url = f"https://www.reddit.com/r/{urllib.parse.quote(subreddit)}/comments/{post_id}.json?limit=100&depth=3"
        api_key = get_scrapingbee_api_key()
        scrapingbee_url = (
            f"https://app.scrapingbee.com/api/v1/"
            f"?api_key={api_key}"
            f"&url={urllib.parse.quote(reddit_url)}"
            "&render_js=false"
        )
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
        req = urllib.request.Request(scrapingbee_url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode())

        if not isinstance(data, list) or len(data) < 2:
            return [], True

        comments_tree = data[1].get("data", {}).get("children", [])
        return flatten_comments(comments_tree), True

    except Exception as e:
        print(f"Comment scrape error for post {post_id}: {str(e)}")
        return [], False


def flatten_comments(comments, parent_id=None):
    flat = []
    for child in comments:
        if child.get("kind") != "t1":
            continue
        comment = child.get("data", {})
        body = comment.get("body", "")
        if not body or body in ("[deleted]", "[removed]"):
            continue
        flat.append({
            "id": comment.get("id"),
            "author": comment.get("author", "unknown"),
            "content": body,
            "upvotes": comment.get("score", 0),
            "created_utc": comment.get("created_utc", 0),
        })
        replies = comment.get("replies")
        if replies and isinstance(replies, dict):
            reply_children = replies.get("data", {}).get("children", [])
            flat.extend(flatten_comments(reply_children, parent_id=comment.get("id")))
    return flat


def normalize_subreddit_name(subreddit: str) -> str:
    import re
    subreddit = subreddit.strip()
    url_pattern = r'(?:https?://)?(?:www\.)?reddit\.com/r/([^/\s]+)'
    match = re.search(url_pattern, subreddit)
    if match:
        return match.group(1)
    if subreddit.startswith('r/'):
        return subreddit[2:]
    return subreddit.strip('/')


def scrape_reddit_posts(subreddit: str) -> List[Dict[str, Any]]:
    try:
        reddit_url = f"https://www.reddit.com/r/{urllib.parse.quote(subreddit)}/new.json?limit=500"
        api_key = get_scrapingbee_api_key()
        scrapingbee_url = (
            f"https://app.scrapingbee.com/api/v1/"
            f"?api_key={api_key}"
            f"&url={urllib.parse.quote(reddit_url)}"
            "&render_js=false"
        )
        headers = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}
        req = urllib.request.Request(scrapingbee_url, headers=headers)
        with urllib.request.urlopen(req, timeout=20) as response:
            data = json.loads(response.read().decode())

        posts = []
        for child in data.get("data", {}).get("children", []):
            post_data = child.get("data", {})
            title = post_data.get("title", "")
            selftext = post_data.get("selftext", "")
            if selftext in ("[removed]", "[deleted]"):
                selftext = ""
            if not title and not selftext:
                continue
            if not post_data.get('created_utc', 0):
                continue
            content = f"{title} {selftext}".strip()
            posts.append({
                'id': post_data.get('id', ''),
                'author': post_data.get('author', 'unknown'),
                'content': content,
                'url': f"https://reddit.com{post_data.get('permalink', '')}",
                'upvotes': post_data.get('score', 0),
                'comments': post_data.get('num_comments', 0),
                'created_utc': post_data.get('created_utc', 0)
            })

        print(f"Scraped {len(posts)} posts from r/{subreddit}")
        return posts

    except Exception as e:
        print(f"Scrape error r/{subreddit}: {str(e)}")
        return []
