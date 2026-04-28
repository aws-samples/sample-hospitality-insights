"""
Lambda function for content intelligence dashboard.
Provides:
  - Top keywords driving negative sentiment (ranked, with sentiment breakdown)
  - Issue type breakdown over time (stacked area chart buckets)
  - Post volume heatmap data (hour-of-day x day-of-week for last 7 days)
"""
import json
import os
import time
from collections import defaultdict
from decimal import Decimal
from typing import Dict, List, Any, Optional
import boto3

from table_resolver import get_analysis_results_table

DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat']


class DecimalEncoder(json.JSONEncoder):
    def default(self, obj):
        if isinstance(obj, Decimal):
            return float(obj)
        return super().default(obj)


def _cors_headers(methods: str = 'GET,OPTIONS') -> Dict[str, str]:
    return {
        'Content-Type': 'application/json',
        'Access-Control-Allow-Origin': '*',
        'Access-Control-Allow-Headers': 'Content-Type,Authorization',
        'Access-Control-Allow-Methods': methods,
    }


def scan_period(minutes: int) -> List[Dict[str, Any]]:
    """Scan analysis results for the last N minutes."""
    table = get_analysis_results_table()
    start_ts = int(time.time() * 1000) - (minutes * 60 * 1000)

    items: List[Dict[str, Any]] = []
    kwargs: Dict[str, Any] = {
        'FilterExpression': '#ts >= :start',
        'ExpressionAttributeNames': {'#ts': 'timestamp'},
        'ExpressionAttributeValues': {':start': start_ts},
    }
    while True:
        resp = table.scan(**kwargs)
        items.extend(resp.get('Items', []))
        if 'LastEvaluatedKey' not in resp:
            break
        kwargs['ExclusiveStartKey'] = resp['LastEvaluatedKey']

    return items


def build_keyword_rankings(items: List[Dict[str, Any]], top_n: int = 20) -> List[Dict[str, Any]]:
    """
    Rank keywords by negative-sentiment mention count.
    Returns list sorted by negative count desc, with full sentiment breakdown.
    """
    kw: Dict[str, Dict[str, int]] = defaultdict(lambda: {'positive': 0, 'negative': 0, 'neutral': 0, 'total': 0})

    for item in items:
        sentiment = item.get('sentimentType', 'neutral')
        if sentiment == 'mixed':
            sentiment = 'neutral'
        keywords = list(item.get('keywordMatches', [])) + list(item.get('hashtagMatches', []))
        for kw_val in keywords:
            kw[kw_val]['total'] += 1
            if sentiment in kw[kw_val]:
                kw[kw_val][sentiment] += 1

    ranked = sorted(
        [{'keyword': k, **v} for k, v in kw.items()],
        key=lambda x: x['negative'],
        reverse=True
    )
    return ranked[:top_n]


ISSUE_TYPES = ('outage', 'billing', 'staff', 'cleanliness', 'noise', 'amenities', 'food', 'value', 'other', 'none')

def build_issue_breakdown(items: List[Dict[str, Any]], negative_only: bool = False) -> List[Dict[str, Any]]:
    """
    Aggregate issue type counts into hourly buckets for a stacked area chart.
    If negative_only=True, only includes negative sentiment posts.
    """
    bucket_ms = 60 * 60 * 1000  # 1 hour
    buckets: Dict[int, Dict[str, int]] = defaultdict(lambda: {t: 0 for t in ISSUE_TYPES})

    for item in items:
        if negative_only and item.get('sentimentType') != 'negative':
            continue
        ts = item.get('timestamp', 0)
        if not ts:
            continue
        bucket = (ts // bucket_ms) * bucket_ms
        issue = item.get('issueType', 'none')
        if issue not in ISSUE_TYPES:
            issue = 'other'
        buckets[bucket][issue] += 1

    result = [
        {'timestamp': ts, **counts}
        for ts, counts in sorted(buckets.items())
    ]
    return result


def build_volume_heatmap(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Build a 7x24 heatmap of post volume by day-of-week and hour-of-day.
    Returns list of {day, hour, count, negative, positive, neutral} objects.
    """
    import datetime
    grid: Dict[tuple, Dict[str, int]] = defaultdict(lambda: {'count': 0, 'negative': 0, 'positive': 0, 'neutral': 0})

    for item in items:
        ts_ms = item.get('timestamp', 0)
        if not ts_ms:
            continue
        ts_sec = int(ts_ms) // 1000
        dt = datetime.datetime.utcfromtimestamp(ts_sec)
        day_idx = (dt.weekday() + 1) % 7  # 0=Sun
        hour = dt.hour
        sentiment = item.get('sentimentType', 'neutral')
        if sentiment == 'mixed':
            sentiment = 'neutral'
        grid[(day_idx, hour)]['count'] += 1
        if sentiment in ('negative', 'positive', 'neutral'):
            grid[(day_idx, hour)][sentiment] += 1

    result = []
    for day_idx in range(7):
        for hour in range(24):
            cell = grid.get((day_idx, hour), {'count': 0, 'negative': 0, 'positive': 0, 'neutral': 0})
            result.append({
                'day': DAYS[day_idx],
                'dayIndex': day_idx,
                'hour': hour,
                'count': cell['count'],
                'negative': cell['negative'],
                'positive': cell['positive'],
                'neutral': cell['neutral'],
            })
    return result


def build_keyword_trends(items: List[Dict[str, Any]], top_n: int = 5) -> List[Dict[str, Any]]:
    """
    Track the top N negative keywords over time, bucketed by hour.
    Returns: [{keyword, dataPoints: [{timestamp, count}]}]
    """
    bucket_ms = 60 * 60 * 1000  # 1 hour

    # First find top N keywords by negative count
    kw_neg: Dict[str, int] = {}
    for item in items:
        sentiment = item.get('sentimentType', 'neutral')
        if sentiment != 'negative':
            continue
        keywords = list(item.get('keywordMatches', [])) + list(item.get('hashtagMatches', []))
        for kw_val in keywords:
            kw_neg[kw_val] = kw_neg.get(kw_val, 0) + 1

    top_keywords = sorted(kw_neg, key=lambda k: kw_neg[k], reverse=True)[:top_n]
    if not top_keywords:
        return []

    # Bucket negative mentions per keyword per hour
    buckets: Dict[str, Dict[int, int]] = {kw: defaultdict(int) for kw in top_keywords}
    for item in items:
        sentiment = item.get('sentimentType', 'neutral')
        if sentiment != 'negative':
            continue
        ts = item.get('timestamp', 0)
        if not ts:
            continue
        bucket = (int(ts) // bucket_ms) * bucket_ms
        keywords = list(item.get('keywordMatches', [])) + list(item.get('hashtagMatches', []))
        for kw_val in keywords:
            if kw_val in buckets:
                buckets[kw_val][bucket] += 1

    result = []
    for kw in top_keywords:
        data_points = [
            {'timestamp': ts, 'count': count}
            for ts, count in sorted(buckets[kw].items())
        ]
        result.append({'keyword': kw, 'dataPoints': data_points})
    return result


def build_location_breakdown(items: List[Dict[str, Any]], top_n: int = 100) -> List[Dict[str, Any]]:
    """
    Aggregate location mentions with sentiment breakdown.
    Returns top N locations sorted by total mention count.
    """
    loc: Dict[str, Dict[str, int]] = defaultdict(lambda: {'positive': 0, 'negative': 0, 'neutral': 0, 'total': 0})

    for item in items:
        locations = list(item.get('locationMatches', []))
        if not locations:
            continue
        sentiment = item.get('sentimentType', 'neutral')
        if sentiment == 'mixed':
            sentiment = 'neutral'
        for location in locations:
            loc[location]['total'] += 1
            if sentiment in loc[location]:
                loc[location][sentiment] += 1

    ranked = sorted(
        [{'location': l, **v} for l, v in loc.items()],
        key=lambda x: x['total'],
        reverse=True
    )
    return ranked[:top_n]


def lambda_handler(event, context):
    try:
        params = event.get('queryStringParameters') or {}
        period_hours = int(params.get('hours', '24'))
        period_hours = min(max(period_hours, 1), 168)  # clamp 1h–7d

        items = scan_period(period_hours * 60)
        print(f"content_intelligence: scanned {len(items)} items for last {period_hours}h")

        body = {
            'periodHours': period_hours,
            'keywordRankings': build_keyword_rankings(items),
            'categoryBreakdown': build_issue_breakdown(items, negative_only=False),
            'issueBreakdown': build_issue_breakdown(items, negative_only=True),
            'volumeHeatmap': build_volume_heatmap(items),
            'keywordTrends': build_keyword_trends(items),
            'locationBreakdown': build_location_breakdown(items),
        }

        return {
            'statusCode': 200,
            'headers': _cors_headers(),
            'body': json.dumps(body, cls=DecimalEncoder),
        }

    except Exception as e:
        print(f"content_intelligence error: {e}")
        return {
            'statusCode': 500,
            'headers': _cors_headers(),
            'body': json.dumps({'error': str(e)}),
        }
