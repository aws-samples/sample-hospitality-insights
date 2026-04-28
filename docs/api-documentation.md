# API Documentation

## Hospitality Insights - REST API Reference

This document provides comprehensive documentation for all REST API endpoints in the Hospitality Insights application.

## Base URL

```
https://api.example.com
```

## Authentication

All API endpoints (except health check) require authentication using JWT tokens from Amazon Cognito.

**Authentication Header**:
```
Authorization: Bearer <ID_TOKEN>
```

**Token Acquisition**:
1. User authenticates with Cognito User Pool
2. Cognito returns ID token, access token, and refresh token
3. Include ID token in Authorization header for all API requests

**Token Expiration**: 24 hours

## Common Response Codes

| Code | Description |
|------|-------------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request (invalid input) |
| 401 | Unauthorized (missing or invalid token) |
| 403 | Forbidden (insufficient permissions) |
| 404 | Not Found |
| 429 | Too Many Requests (rate limited) |
| 500 | Internal Server Error |

## Error Response Format

```json
{
  "error": "Error message",
  "code": "ERROR_CODE",
  "timestamp": 1708531200000
}
```


## Chatbot API

### POST /api/chatbot

Send a message to the AI sentiment assistant. The chatbot uses an AgentCore Runtime agent backed by live sentiment data from the Analysis Results and Insights tables to answer natural-language questions about brand sentiment.

**Authorization**: Required (Admin or Regular User)

**Request Body**:
```json
{
  "message": "What's the current sentiment on Twitter?",
  "sessionId": "optional-uuid-for-conversation-continuity"
}
```

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `message` | string | Yes | The user's question |
| `sessionId` | string | No | UUID to maintain conversation context across requests. Auto-generated if omitted. |

**Response** (200 OK):
```json
{
  "reply": "In the last 24 hours, Twitter sentiment is 45% positive, 35% negative, and 20% neutral. The main negative driver is an outage-related spike with 15 posts...",
  "sessionId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
}
```

**Error Responses**:
- `400` — Missing or empty `message`
- `405` — Method not allowed (only POST supported)
- `500` — Agent runtime not configured or unreachable

**Example**:
```bash
curl -X POST https://api.example.com/api/chatbot \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Are there any negative sentiment spikes right now?",
    "sessionId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
  }'
```

**Notes**:
- The agent is automatically provided with live sentiment data from the last 60 minutes and recent insights
- Supports demo mode via `table_resolver` — when demo mode is active, the chatbot queries scrubbed tables
- Session IDs allow multi-turn conversations within the same agent session

---

## Dashboard APIs

### GET /api/dashboard/realtime

Get real-time sentiment metrics for the last hour.

**Authorization**: Required (Admin or Regular User)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "timestamp": 1708531200000,
  "platforms": {
    "twitter": {
      "sentiment": {
        "positive": 0.45,
        "negative": 0.35,
        "neutral": 0.20
      },
      "emotions": {
        "anger": 0.25,
        "joy": 0.40,
        "sadness": 0.20,
        "fear": 0.15
      },
      "postCount": 1250,
      "issueTypes": {
        "outage": 15,
        "brand": 30,
        "news": 10
      }
    },
    "reddit": { /* ... */ },
    "tripadvisor": { /* ... */ }
  },
  "trendingTopics": [
    {
      "keyword": "product launch",
      "count": 450,
      "sentiment": "positive"
    },
    {
      "hashtag": "#outage",
      "count": 120,
      "sentiment": "negative"
    }
  ],
  "recentAlerts": [
    {
      "alertId": "alert789",
      "timestamp": 1708530000000,
      "platform": "twitter",
      "severity": "high",
      "issueType": "outage"
    }
  ]
}
```

**Cache**: 30 seconds

**Example**:
```bash
curl -X GET https://api.example.com/api/dashboard/realtime \
  -H "Authorization: Bearer <TOKEN>"
```


### GET /api/dashboard/historical

Get historical sentiment trends with filtering.

**Authorization**: Required (Admin or Regular User)

**Query Parameters**:
- `period` (required): Time period - `24h`, `7d`, `30d`, `90d`
- `platform` (optional): Filter by platform - `twitter`, `reddit`, `tripadvisor`
- `sentiment` (optional): Filter by sentiment - `positive`, `negative`, `neutral`
- `keyword` (optional): Filter by keyword match
- `startDate` (optional): Start timestamp (epoch milliseconds)
- `endDate` (optional): End timestamp (epoch milliseconds)

**Response** (200 OK):
```json
{
  "period": "7d",
  "startDate": 1707926400000,
  "endDate": 1708531200000,
  "dataPoints": [
    {
      "timestamp": 1707926400000,
      "sentiment": {
        "positive": 0.50,
        "negative": 0.30,
        "neutral": 0.20
      },
      "postCount": 5420
    },
    {
      "timestamp": 1708012800000,
      "sentiment": {
        "positive": 0.48,
        "negative": 0.32,
        "neutral": 0.20
      },
      "postCount": 5680
    }
  ],
  "summary": {
    "totalPosts": 38500,
    "averageSentiment": {
      "positive": 0.47,
      "negative": 0.33,
      "neutral": 0.20
    },
    "topKeywords": [
      {"keyword": "product", "count": 1200},
      {"keyword": "service", "count": 980}
    ]
  }
}
```

**Cache**: 30 seconds (per unique query)

**Example**:
```bash
curl -X GET "https://api.example.com/api/dashboard/historical?period=7d&platform=twitter" \
  -H "Authorization: Bearer <TOKEN>"
```

## Alert APIs

### GET /api/alerts

Get alert history with filtering and pagination.

**Authorization**: Required (Admin or Regular User)

**Query Parameters**:
- `startDate` (optional): Start timestamp (epoch milliseconds)
- `endDate` (optional): End timestamp (epoch milliseconds)
- `platform` (optional): Filter by platform
- `issueType` (optional): Filter by issue type - `outage`, `brand`
- `severity` (optional): Filter by severity - `low`, `medium`, `high`
- `status` (optional): Filter by status - `new`, `acknowledged`, `resolved`
- `limit` (optional): Number of results (default: 50, max: 100)
- `nextToken` (optional): Pagination token

**Response** (200 OK):
```json
{
  "alerts": [
    {
      "alertId": "alert789",
      "timestamp": 1708531200000,
      "platform": "twitter",
      "issueType": "outage",
      "severity": "high",
      "sentimentMetrics": {
        "before": {
          "positive": 0.60,
          "negative": 0.25,
          "neutral": 0.15
        },
        "after": {
          "positive": 0.20,
          "negative": 0.70,
          "neutral": 0.10
        }
      },
      "samplePosts": [
        {
          "postId": "post456",
          "content": "Service is down!",
          "timestamp": 1708531200000,
          "author": "@user123",
          "url": "https://twitter.com/user123/status/post456"
        }
      ],
      "recommendedActions": [
        "Check service status",
        "Prepare customer communication"
      ],
      "status": "new",
      "notes": []
    }
  ],
  "nextToken": "PAGINATION_TOKEN_HERE"
}
```

**Example**:
```bash
curl -X GET "https://api.example.com/api/alerts?severity=high&limit=20" \
  -H "Authorization: Bearer <TOKEN>"
```


## Admin APIs - Source Management

### GET /api/admin/sources

Get all configured social media sources.

**Authorization**: Required (Admin only)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "sources": [
    {
      "sourceId": "source123",
      "platform": "twitter",
      "type": "api",
      "apiEndpoint": "https://api.twitter.com/2/tweets/search/recent",
      "credentialId": "twitter-creds-001",
      "scrapingInterval": "5min",
      "enabled": true,
      "lastScrapedAt": 1708531200000,
      "status": "active"
    },
    {
      "sourceId": "source456",
      "platform": "reddit",
      "type": "scraping",
      "url": "https://reddit.com/r/technology",
      "subreddit": "technology",
      "scrapingInterval": "15min",
      "enabled": true,
      "lastScrapedAt": 1708530900000,
      "status": "active"
    }
  ]
}
```

**Example**:
```bash
curl -X GET https://api.example.com/api/admin/sources \
  -H "Authorization: Bearer <TOKEN>"
```

### POST /api/admin/sources

Create a new social media source.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "platform": "twitter",
  "type": "api",
  "apiEndpoint": "https://api.twitter.com/2/tweets/search/recent",
  "credentialId": "twitter-creds-001",
  "scrapingInterval": "5min",
  "enabled": true
}
```

**For Reddit**:
```json
{
  "platform": "reddit",
  "type": "scraping",
  "url": "https://reddit.com/r/technology",
  "subreddit": "technology",
  "scrapingInterval": "15min",
  "enabled": true
}
```

**Response** (201 Created):
```json
{
  "sourceId": "source789",
  "message": "Source created successfully"
}
```

**Validation Rules**:
- `platform`: Must be one of: twitter, reddit, tripadvisor
- `type`: Must be one of: api, scraping
- `scrapingInterval`: Must be one of: 1min, 5min, 15min, 30min, 1hour
- `subreddit`: Required only for Reddit platform
- `credentialId`: Optional (public scraping if not provided)

**Example**:
```bash
curl -X POST https://api.example.com/api/admin/sources \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "twitter",
    "type": "api",
    "scrapingInterval": "5min",
    "enabled": true
  }'
```

### PUT /api/admin/sources/{sourceId}

Update an existing source.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `sourceId`: Source identifier

**Request Body**: Same as POST (all fields optional)

**Response** (200 OK):
```json
{
  "message": "Source updated successfully"
}
```

**Example**:
```bash
curl -X PUT https://api.example.com/api/admin/sources/source123 \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "enabled": false
  }'
```

### DELETE /api/admin/sources/{sourceId}

Delete a source.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `sourceId`: Source identifier

**Response** (200 OK):
```json
{
  "message": "Source deleted successfully"
}
```

**Example**:
```bash
curl -X DELETE https://api.example.com/api/admin/sources/source123 \
  -H "Authorization: Bearer <TOKEN>"
```


## Admin APIs - Credential Management

### POST /api/admin/credentials

Store API credentials in Secrets Manager.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "platform": "twitter",
  "credentials": {
    "apiKey": "your-api-key",
    "apiSecret": "your-api-secret",
    "accessToken": "your-access-token",
    "accessTokenSecret": "your-access-token-secret"
  }
}
```

**Response** (201 Created):
```json
{
  "credentialId": "twitter-creds-001",
  "message": "Credentials stored successfully"
}
```

**Security**:
- Credentials encrypted at rest in Secrets Manager
- Never returned in API responses
- All access logged to CloudWatch

**Example**:
```bash
curl -X POST https://api.example.com/api/admin/credentials \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "twitter",
    "credentials": {
      "apiKey": "...",
      "apiSecret": "..."
    }
  }'
```

### PUT /api/admin/credentials/{credentialId}

Update existing credentials.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `credentialId`: Credential identifier

**Request Body**: Same as POST

**Response** (200 OK):
```json
{
  "message": "Credentials updated successfully"
}
```

### DELETE /api/admin/credentials/{credentialId}

Delete credentials.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `credentialId`: Credential identifier

**Response** (200 OK):
```json
{
  "message": "Credentials deleted successfully"
}
```

## Admin APIs - Keyword Management

### GET /api/admin/keywords

Get all configured keywords and hashtags.

**Authorization**: Required (Admin only)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "keywords": [
    {
      "keywordId": "kw001",
      "type": "keyword",
      "value": "product launch",
      "category": "marketing",
      "enabled": true,
      "matchCount": 1250,
      "createdAt": 1708531200000
    },
    {
      "keywordId": "kw002",
      "type": "hashtag",
      "value": "#outage",
      "category": "issue",
      "enabled": true,
      "matchCount": 450,
      "createdAt": 1708531200000
    }
  ]
}
```

**Example**:
```bash
curl -X GET https://api.example.com/api/admin/keywords \
  -H "Authorization: Bearer <TOKEN>"
```

### POST /api/admin/keywords

Create a new keyword or hashtag.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "type": "keyword",
  "value": "product launch",
  "category": "marketing",
  "enabled": true
}
```

**For Hashtags**:
```json
{
  "type": "hashtag",
  "value": "#outage",
  "category": "issue",
  "enabled": true
}
```

**Response** (201 Created):
```json
{
  "keywordId": "kw003",
  "message": "Keyword created successfully"
}
```

**Validation Rules**:
- `type`: Must be `keyword` or `hashtag`
- `value`: For hashtags, # prefix is auto-added if missing
- No duplicate values allowed
- No special characters in keywords (except spaces)

**Example**:
```bash
curl -X POST https://api.example.com/api/admin/keywords \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "keyword",
    "value": "new feature",
    "category": "product",
    "enabled": true
  }'
```

### PUT /api/admin/keywords/{keywordId}

Update an existing keyword.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `keywordId`: Keyword identifier

**Request Body**: Same as POST (all fields optional)

**Response** (200 OK):
```json
{
  "message": "Keyword updated successfully"
}
```

### DELETE /api/admin/keywords/{keywordId}

Delete a keyword.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `keywordId`: Keyword identifier

**Response** (200 OK):
```json
{
  "message": "Keyword deleted successfully"
}
```


## Admin APIs - Brand Configuration

### GET /api/admin/brand

Get brand configuration.

**Authorization**: Required (Admin only)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "configId": "default",
  "brandName": "Acme Corp",
  "companyName": "Acme Corporation Inc.",
  "aliases": [
    "ACME",
    "Acme",
    "AcmeCorp"
  ],
  "createdAt": 1708531200000,
  "updatedAt": 1708531200000
}
```

**Example**:
```bash
curl -X GET https://api.example.com/api/admin/brand \
  -H "Authorization: Bearer <TOKEN>"
```

### PUT /api/admin/brand

Update brand configuration.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "brandName": "Acme Corp",
  "companyName": "Acme Corporation Inc.",
  "aliases": [
    "ACME",
    "Acme",
    "AcmeCorp"
  ]
}
```

**Response** (200 OK):
```json
{
  "message": "Brand configuration updated successfully"
}
```

**Validation Rules**:
- `brandName`: Required, 1-100 characters
- `companyName`: Optional, 1-100 characters
- `aliases`: Optional array, max 20 items

**Example**:
```bash
curl -X PUT https://api.example.com/api/admin/brand \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "brandName": "Acme Corp",
    "aliases": ["ACME", "Acme"]
  }'
```

## Admin APIs - Alert Configuration

### GET /api/admin/alerts/config

Get alert configuration.

**Authorization**: Required (Admin only)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "configs": [
    {
      "configId": "config001",
      "platform": "twitter",
      "thresholds": {
        "negativeSentimentPercent": 50,
        "spikeMultiplier": 2.0,
        "minimumPosts": 10
      },
      "severityRules": {
        "high": {
          "negativeSentimentPercent": 70,
          "spikeMultiplier": 3.0
        },
        "medium": {
          "negativeSentimentPercent": 60,
          "spikeMultiplier": 2.5
        },
        "low": {
          "negativeSentimentPercent": 50,
          "spikeMultiplier": 2.0
        }
      },
      "routingRules": {
        "high": "arn:aws:sns:us-east-1:123456789012:high-priority-alerts",
        "medium": "arn:aws:sns:us-east-1:123456789012:medium-priority-alerts",
        "low": "arn:aws:sns:us-east-1:123456789012:low-priority-alerts"
      },
      "enabled": true
    }
  ]
}
```

**Example**:
```bash
curl -X GET https://api.example.com/api/admin/alerts/config \
  -H "Authorization: Bearer <TOKEN>"
```

### POST /api/admin/alerts/config

Create alert configuration.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "platform": "twitter",
  "thresholds": {
    "negativeSentimentPercent": 50,
    "spikeMultiplier": 2.0,
    "minimumPosts": 10
  },
  "severityRules": {
    "high": {
      "negativeSentimentPercent": 70,
      "spikeMultiplier": 3.0
    },
    "medium": {
      "negativeSentimentPercent": 60,
      "spikeMultiplier": 2.5
    },
    "low": {
      "negativeSentimentPercent": 50,
      "spikeMultiplier": 2.0
    }
  },
  "routingRules": {
    "high": "arn:aws:sns:us-east-1:123456789012:high-priority-alerts",
    "medium": "arn:aws:sns:us-east-1:123456789012:medium-priority-alerts",
    "low": "arn:aws:sns:us-east-1:123456789012:low-priority-alerts"
  },
  "enabled": true
}
```

**Response** (201 Created):
```json
{
  "configId": "config002",
  "message": "Alert configuration created successfully"
}
```

**Validation Rules**:
- `negativeSentimentPercent`: 0-100
- `spikeMultiplier`: 1.0-10.0
- `minimumPosts`: 1-1000
- `routingRules`: Valid SNS topic ARNs

**Example**:
```bash
curl -X POST https://api.example.com/api/admin/alerts/config \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "platform": "facebook",
    "thresholds": {
      "negativeSentimentPercent": 55,
      "spikeMultiplier": 2.5,
      "minimumPosts": 15
    },
    "enabled": true
  }'
```

### PUT /api/admin/alerts/config/{configId}

Update alert configuration.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `configId`: Configuration identifier

**Request Body**: Same as POST (all fields optional)

**Response** (200 OK):
```json
{
  "message": "Alert configuration updated successfully"
}
```

### DELETE /api/admin/alerts/config/{configId}

Delete alert configuration.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `configId`: Configuration identifier

**Response** (200 OK):
```json
{
  "message": "Alert configuration deleted successfully"
}
```


## Admin APIs - Platform Configuration

### GET /api/admin/platform/config

Get platform-specific configuration.

**Authorization**: Required (Admin or PowerUser)

**Query Parameters**: None

**Response** (200 OK):
```json
{
  "platforms": [
    {
      "platform": "twitter",
      "enabled": true,
      "connectionStatus": "active",
      "lastCheck": 1708531200000,
      "statistics": {
        "totalPosts": 125000,
        "postsToday": 5420,
        "lastScraped": 1708531200000
      }
    },
    {
      "platform": "reddit",
      "enabled": true,
      "connectionStatus": "active",
      "lastCheck": 1708531200000,
      "statistics": {
        "totalPosts": 98000,
        "postsToday": 4200,
        "lastScraped": 1708531100000
      },
      "subreddit": "technology"
    }
  ]
}
```

**Example**:
```bash
curl -X GET https://api.example.com/api/admin/platform/config \
  -H "Authorization: Bearer <TOKEN>"
```

### PUT /api/admin/platform/config/{platform}

Update platform configuration.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `platform`: Platform name (twitter, reddit, tripadvisor)

**Request Body**:
```json
{
  "enabled": true
}
```

**For Reddit**:
```json
{
  "enabled": true,
  "subreddit": "technology"
}
```

**Response** (200 OK):
```json
{
  "message": "Platform configuration updated successfully"
}
```

**Example**:
```bash
curl -X PUT https://api.example.com/api/admin/platform/config/reddit \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "enabled": true,
    "subreddit": "programming"
  }'
```

## Admin APIs - User Management

### POST /api/admin/users

Create a new user.

**Authorization**: Required (Admin only)

**Request Body**:
```json
{
  "email": "user@example.com",
  "role": "RegularUser",
  "temporaryPassword": "TempPass123!"
}
```

**Response** (201 Created):
```json
{
  "userId": "user-uuid",
  "message": "User created successfully. Temporary password sent to email."
}
```

**Validation Rules**:
- `email`: Valid email format
- `role`: Must be `Admin` or `RegularUser`
- `temporaryPassword`: Must meet password policy (12+ chars, uppercase, lowercase, number, special char)

**Example**:
```bash
curl -X POST https://api.example.com/api/admin/users \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "newuser@example.com",
    "role": "RegularUser",
    "temporaryPassword": "TempPass123!"
  }'
```

### PUT /api/admin/users/{userId}/role

Update user role.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `userId`: User identifier

**Request Body**:
```json
{
  "role": "Admin"
}
```

**Response** (200 OK):
```json
{
  "message": "User role updated successfully"
}
```

**Example**:
```bash
curl -X PUT https://api.example.com/api/admin/users/user-uuid/role \
  -H "Authorization: Bearer <TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "role": "Admin"
  }'
```

### DELETE /api/admin/users/{userId}

Delete a user.

**Authorization**: Required (Admin only)

**Path Parameters**:
- `userId`: User identifier

**Response** (200 OK):
```json
{
  "message": "User deleted successfully"
}
```

**Example**:
```bash
curl -X DELETE https://api.example.com/api/admin/users/user-uuid \
  -H "Authorization: Bearer <TOKEN>"
```

## Rate Limiting

All API endpoints are subject to rate limiting:

- **Per User**: 1000 requests per second
- **Burst**: 2000 requests
- **Response Header**: `X-RateLimit-Remaining`

**Rate Limit Exceeded Response** (429):
```json
{
  "error": "Rate limit exceeded",
  "retryAfter": 60
}
```

## Pagination

Endpoints that return lists support pagination:

**Request**:
```
GET /api/alerts?limit=50&nextToken=<token>
```

**Response**:
```json
{
  "items": [...],
  "nextToken": "PAGINATION_TOKEN_HERE"
}
```

**Rules**:
- Default `limit`: 50
- Maximum `limit`: 100
- Include `nextToken` from response in next request
- `nextToken` is null when no more results

## Caching

Some endpoints implement caching:

| Endpoint | Cache Duration |
|----------|----------------|
| GET /api/dashboard/realtime | 30 seconds |
| GET /api/dashboard/historical | 30 seconds |

**Cache Headers**:
```
Cache-Control: max-age=30
X-Cache: HIT
```

## WebSocket Support

**Not Supported**: This API uses REST with auto-refresh. WebSocket support is out of scope.

## API Versioning

**Current Version**: v1

**Version in URL**: Not used (implicit v1)

**Future Versions**: Will use URL versioning (e.g., `/v2/api/...`)

## SDK Examples

### JavaScript/TypeScript

```typescript
import axios from 'axios';

const api = axios.create({
  baseURL: 'https://api.example.com',
  headers: {
    'Authorization': `Bearer ${idToken}`
  }
});

// Get realtime metrics
const metrics = await api.get('/api/dashboard/realtime');
console.log(metrics.data);

// Create keyword
await api.post('/api/admin/keywords', {
  type: 'keyword',
  value: 'new feature',
  category: 'product',
  enabled: true
});
```

### Python

```python
import requests

headers = {
    'Authorization': f'Bearer {id_token}'
}

# Get realtime metrics
response = requests.get(
    'https://api.example.com/api/dashboard/realtime',
    headers=headers
)
metrics = response.json()

# Create keyword
response = requests.post(
    'https://api.example.com/api/admin/keywords',
    headers=headers,
    json={
        'type': 'keyword',
        'value': 'new feature',
        'category': 'product',
        'enabled': True
    }
)
```

### cURL

```bash
# Get realtime metrics
curl -X GET https://api.example.com/api/dashboard/realtime \
  -H "Authorization: Bearer ${ID_TOKEN}"

# Create keyword
curl -X POST https://api.example.com/api/admin/keywords \
  -H "Authorization: Bearer ${ID_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "type": "keyword",
    "value": "new feature",
    "category": "product",
    "enabled": true
  }'
```

## Testing

### Postman Collection

A Postman collection is available for testing all endpoints:
- Import collection from `postman/{ProjectName}-api.json`
- Set environment variable `ID_TOKEN` with your Cognito token
- Set environment variable `BASE_URL` to your API Gateway URL

### Integration Tests

Run integration tests:
```bash
cd tests/integration
python -m pytest test_api_endpoints.py -v
```

---

**Document Version**: 1.1  
**Last Updated**: 2026-03-26  
**Status**: Complete
