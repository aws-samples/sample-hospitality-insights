# Dashboard Lambda Functions

Backend Lambda functions for the Hospitality Insights dashboard.

## Functions

### realtime.py
Provides real-time sentiment metrics by platform with 30-second caching. Uses the `platform-timestamp-index` GSI to query results per platform efficiently, avoiding full table scans.

**Endpoint**: `GET /api/dashboard/realtime`

**Response**:
```json
{
  "timestamp": 1234567890,
  "platforms": [
    {
      "platform": "twitter",
      "totalPosts": 100,
      "sentimentDistribution": {
        "positive": 50,
        "negative": 30,
        "neutral": 20
      },
      "averageEmotions": {
        "anger": 0.2,
        "joy": 0.5,
        "sadness": 0.1,
        "fear": 0.2
      },
      "topKeywords": [
        {"keyword": "test", "count": 10}
      ],
      "topHashtags": [
        {"hashtag": "#test", "count": 5}
      ]
    }
  ],
  "trendingTopics": [
    {
      "topic": "trending",
      "count": 50,
      "sentiment": "positive"
    }
  ],
  "recentAlerts": []
}
```

### content_intelligence.py
Provides content intelligence analytics including keyword rankings, issue breakdowns, volume heatmap, keyword trends, and location breakdown.

**Endpoint**: `GET /api/dashboard/content-intelligence`

**Query Parameters**:
- `hours`: Lookback window in hours (1–168, default: 24)

**Response**:
```json
{
  "periodHours": 24,
  "keywordRankings": [
    {
      "keyword": "wifi",
      "negative": 42,
      "positive": 5,
      "neutral": 3,
      "total": 50
    }
  ],
  "categoryBreakdown": [
    { "timestamp": 1234567890000, "outage": 2, "billing": 1, "staff": 0, "..." : "..." }
  ],
  "issueBreakdown": [
    { "timestamp": 1234567890000, "outage": 2, "billing": 1, "staff": 0, "..." : "..." }
  ],
  "volumeHeatmap": [
    {
      "day": "Mon",
      "dayIndex": 1,
      "hour": 14,
      "count": 37,
      "negative": 12,
      "positive": 18,
      "neutral": 7
    }
  ],
  "keywordTrends": [
    {
      "keyword": "wifi",
      "dataPoints": [{ "timestamp": 1234567890000, "count": 5 }]
    }
  ],
  "locationBreakdown": [
    { "location": "New York", "positive": 10, "negative": 3, "neutral": 2, "total": 15 }
  ]
}
```

**Notes**:
- `volumeHeatmap` returns 168 entries (7 days × 24 hours), always fully populated (zero-filled for empty cells)
- Each heatmap cell includes a sentiment breakdown (`negative`, `positive`, `neutral`); `mixed` sentiment is counted as `neutral`
- `categoryBreakdown` includes all posts; `issueBreakdown` includes only negative-sentiment posts
- Day index uses 0=Sun..6=Sat convention

### historical.py
Provides historical trends with filtering by platform, sentiment, keywords, and time period.

**Endpoint**: `GET /api/dashboard/historical`

**Query Parameters**:
- `period`: Time period (24h, 7d, 30d, 90d)
- `platforms`: Comma-separated list of platforms (optional)
- `sentimentTypes`: Comma-separated list of sentiment types (optional)
- `keywords`: Comma-separated list of keywords (optional)

**Response**:
```json
{
  "period": "7d",
  "dataPoints": [
    {
      "timestamp": 1234567890,
      "platform": "twitter",
      "sentimentDistribution": {
        "positive": 50,
        "negative": 30,
        "neutral": 20
      },
      "emotions": {
        "anger": 0.2,
        "joy": 0.5,
        "sadness": 0.1,
        "fear": 0.2
      }
    }
  ],
  "posts": []
}
```

## Testing

### Unit Tests

Run unit tests for individual functions:

```bash
# Test realtime function
python -m pytest test_realtime.py -v

# Test historical function
python -m pytest test_historical.py -v
```

### Integration Tests

Run integration tests:

```bash
python -m pytest test_integration.py -v
```

### All Tests

Run all tests:

```bash
python -m pytest -v
```

### Test Coverage

Generate test coverage report:

```bash
python -m pytest --cov=. --cov-report=html
```

## Deployment

### Package Functions

Create deployment packages:

```bash
# Package realtime function
zip realtime.zip realtime.py

# Package historical function
zip historical.zip historical.py
```

### Deploy to AWS

Deploy using the deployment script:

```bash
./deploy.sh dev
```

Or deploy manually:

```bash
# Deploy realtime function
aws lambda update-function-code \
    --function-name {ProjectName}-dashboard-realtime-dev \
    --zip-file fileb://realtime.zip \
    --region us-east-1

# Deploy historical function
aws lambda update-function-code \
    --function-name {ProjectName}-dashboard-historical-dev \
    --zip-file fileb://historical.zip \
    --region us-east-1
```

## Environment Variables

Both functions require the following environment variables:

- `ANALYSIS_RESULTS_TABLE`: DynamoDB table name for analysis results
- `ENVIRONMENT`: Environment name (dev, staging, prod)

## Performance

### Caching

Both functions implement 30-second caching to reduce DynamoDB reads and improve response times:

- Realtime function: Caches all data for 30 seconds
- Historical function: Caches per unique query for 30 seconds

### Optimization

- Batch processing for large datasets
- Realtime function uses `platform-timestamp-index` GSI — queries per platform instead of full table scans
- Response size limits (100 posts max for historical)
- Memory: 512MB
- Timeout: 30 seconds

## Monitoring

Monitor function performance in CloudWatch:

- Invocation count
- Duration
- Error rate
- Throttles
- DynamoDB read capacity

## Troubleshooting

### High Latency

If response times are slow:
1. Check DynamoDB read capacity
2. Verify cache is working
3. Review CloudWatch logs for errors
4. Confirm `platform-timestamp-index` GSI exists on the analysis results table

### Cache Issues

If cache isn't working:
1. Verify cache duration is set correctly
2. Check Lambda memory isn't being recycled too frequently
3. Review cache key generation logic

### Data Issues

If data looks incorrect:
1. Verify DynamoDB table has correct data
2. Check filter expressions in queries
3. Review aggregation logic
4. Validate time range calculations
