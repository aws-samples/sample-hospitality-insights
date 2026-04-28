# Hospitality Insights

A serverless AWS application that monitors social media platforms for brand sentiment, detects potential issues, and alerts users to negative sentiment spikes using AI-powered analysis.

![Frontend UI](docs/img/frontend-UI.png)

## Architecture

![Architecture Diagram](docs/architecture_diagram.png)

The application is built entirely on serverless AWS infrastructure. An EventBridge Scheduler triggers scraper Lambda functions every 15 minutes, which pull posts from Twitter, Reddit, and TripAdvisor using credentials stored in Secrets Manager. Raw posts land in DynamoDB, then a Step Functions distributed Map pipeline fans out across all pending posts in parallel — each item is scored by AWS Comprehend for sentiment, then passed to Amazon Bedrock (Claude Sonnet 4.6) for issue classification. Aggregated results are written back to DynamoDB and an S3 scan results bucket feeds the Map state's ItemReader for large-scale parallel processing.

On the alerting side, a separate Lambda evaluates analysis results against configurable thresholds (severity, spike multiplier, minimum post count) and fires SNS notifications when negative sentiment spikes are detected. Deduplication is enforced at the data layer — at most one alert per issue type per platform per hour. Alert state (open, acknowledged, resolved) is managed through the API and surfaced in the dashboard.

The frontend is a React application hosted on S3 and served via CloudFront. It communicates with a REST API backed by API Gateway and Lambda, with all requests authenticated through Cognito JWT tokens and role-checked (Admin, PowerUser, RegularUser) on every endpoint. Admin users can configure sources, keywords, alert thresholds, and brand settings through the same API. All infrastructure is defined across 6 modular CloudFormation stacks (Foundation, Data, Auth, Backend, Frontend, Monitoring) and deployed via a single script.

### Scraper & Analysis Workflow

![Step Functions Workflow](docs/img/stepfunctions_graph.png)

The scraping and analysis pipeline runs as a Step Functions distributed Map workflow. Each execution fans out across all configured sources, scrapes posts, runs sentiment analysis via AWS Comprehend, classifies issues via Amazon Bedrock, and stores results in DynamoDB.

## Quick Start

```bash
# 1. Deploy infrastructure
cd cloudformation
./deploy-all.sh

# 2. Deploy frontend
cd ../frontend
npm install
cp .env.example .env
# Edit .env with your AWS config
npm run build
./deploy.sh

# 3. Create admin user
aws cognito-idp admin-create-user \
  --user-pool-id <USER_POOL_ID> \
  --username admin@example.com \
  --user-attributes Name=email,Value=admin@example.com Name=email_verified,Value=true

# 4. Access dashboard
# Visit your CloudFront URL and login
```

## Project Structure

```
hospitality-insights/
├── cloudformation/          # Infrastructure as Code
│   ├── templates/          # CloudFormation templates
│   ├── lambda/             # Lambda function code
│   │   ├── admin/         # Admin APIs
│   │   ├── alerts/        # Alert management
│   │   ├── analysis/      # Sentiment analysis pipeline
│   │   ├── auth/          # Cognito triggers & auth utilities
│   │   ├── chatbot/       # AI chatbot (AgentCore Runtime)
│   │   ├── dashboard/     # Dashboard APIs
│   │   ├── data-transform/ # Data anonymization pipeline
│   │   ├── scrapers/      # Social media scrapers (modular — add your own)
│   │   └── tools/         # On-demand utility functions
│   └── deploy-all.sh      # Deployment script
├── agentcore/              # AgentCore Runtime chatbot agent
│   ├── agent.py           # Strands agent with DynamoDB tools
│   ├── Dockerfile         # Container image for AgentCore
│   ├── deploy.sh          # ECR + AgentCore CLI deployment
│   └── requirements.txt
├── frontend/               # React application
│   ├── src/
│   │   ├── components/    # React components
│   │   ├── pages/         # Page components
│   │   └── services/      # API services
│   └── package.json
├── docs/                   # Documentation
└── README.md              # This file
```

## Prerequisites

- AWS Account with permissions for Lambda, DynamoDB, Cognito, API Gateway, S3, CloudFront
- AWS CLI v2+ configured
- Python 3.14
- Node.js 22+
- AWS Bedrock model access: Claude Sonnet 4.6
- AgentCore CLI (`bedrock-agentcore-starter-toolkit`) — required only for chatbot agent deployment
- Docker — required for building the AgentCore container image

## Deployment

### 1. Deploy Infrastructure

```bash
cd cloudformation

# Deploy all stacks (Foundation, Data, Auth, Backend, Frontend, Monitoring)
./deploy-all.sh

# Or deploy individually
./deploy.sh foundation
./deploy.sh data
./deploy.sh auth
./deploy.sh backend
./deploy.sh frontend
./deploy.sh monitoring
```

**Deployed Resources:**
- 6 CloudFormation nested stacks
- 12 DynamoDB tables (RawPosts, AnalysisResults, Alerts, Insights, Actions, Sources, Keywords, AlertConfig, BrandConfig, PlatformConfig, Brands, People)
- Lambda functions for scraping, analysis, alerts, insights, dashboard, and admin APIs
- API Gateway REST API
- Cognito User Pool
- S3 buckets (frontend, scan results, archival)
- CloudFront distribution
- EventBridge Scheduler for periodic scraping (15-minute intervals)
- SNS topics for alerts
- CloudWatch dashboards and alarms

### 2. Deploy Chatbot Agent (AgentCore)

The AI chatbot runs as a standalone [Bedrock AgentCore](https://docs.aws.amazon.com/bedrock/latest/userguide/agentcore.html) Runtime agent, deployed separately from the Lambda stack. It uses the [Strands Agents](https://github.com/strands-agents/strands-agents-python) SDK with Claude on Bedrock and supports short-term memory (STM) for multi-turn conversations via AgentCore Memory.

The agent has 13 tools for querying sentiment data, searching posts, comparing time periods, managing operations tasks, and browsing properties/people — all backed by direct DynamoDB queries against the live tables.

```bash
cd agentcore

# Optional: override defaults via environment variables
# export AGENT_NAME=hospitality-insights-chatbot-agent
# export AWS_DEFAULT_REGION=us-east-1
# export BEDROCK_MODEL_ID=us.anthropic.claude-sonnet-4-6
# export AGENTCORE_EXECUTION_ROLE=arn:aws:iam::...:role/...

./deploy.sh
```

The deploy script builds a Docker image, pushes it to ECR, deploys via the `agentcore` CLI, and automatically sets the `AGENT_RUNTIME_ARN` environment variable on the chatbot Lambda.

### 3. Deploy Frontend

```bash
cd frontend

# Install dependencies
npm install

# Configure environment
cp .env.example .env
# Edit .env with values from CloudFormation outputs:
# - VITE_USER_POOL_ID
# - VITE_USER_POOL_CLIENT_ID
# - VITE_API_ENDPOINT
# - VITE_AWS_REGION
# - VITE_RUM_APP_ID          (optional — CloudWatch RUM, leave blank to disable)
# - VITE_RUM_IDENTITY_POOL_ID (optional — CloudWatch RUM, leave blank to disable)

# Build
npm run build

# Deploy
./deploy.sh
```

### 4. Create Admin User

```bash
# Get User Pool ID from CloudFormation outputs
USER_POOL_ID=$(aws cloudformation describe-stacks \
  --stack-name {ProjectName}-master-prod \
  --query 'Stacks[0].Outputs[?OutputKey==`UserPoolId`].OutputValue' \
  --output text)

# Create admin user
aws cognito-idp admin-create-user \
  --user-pool-id $USER_POOL_ID \
  --username admin@example.com \
  --user-attributes Name=email,Value=admin@example.com Name=email_verified,Value=true \
  --temporary-password 'TempPassword123!'

# Add to Admin group
aws cognito-idp admin-add-user-to-group \
  --user-pool-id $USER_POOL_ID \
  --username admin@example.com \
  --group-name Admin
```

### 5. Configure System

1. Login to dashboard with admin credentials
2. Navigate to Admin → Sources
3. Add social media sources
4. Configure keywords/hashtags
5. Set alert thresholds
6. Subscribe to SNS alert topics

## Configuration

### Social Media Sources

Add sources through the admin interface:
- Platform: Twitter, Reddit, TripAdvisor
- Type: Public URL or API endpoint
- Interval: 1min, 5min, 15min, 30min, 1hour
- Credentials: OAuth tokens or API keys (stored in Secrets Manager)

> **Reddit note:** The Reddit scraper currently uses ScrapingBee as a web proxy to fetch Reddit's public JSON endpoints. This is included for demo purposes only. Request official Reddit API access at https://www.reddit.com/prefs/apps and use OAuth2 with a registered "script" or "web app" application. The official API provides higher rate limits, structured JSON responses, and won't get blocked. Always ensure your scraping approach complies with Reddit's Terms of Service and API usage policies.

### Alert Thresholds

Configure through admin interface:
- Negative sentiment percentage (default: 50%)
- Spike multiplier (default: 2.0x)
- Minimum posts required (default: 10)
- Alert cooldown period (default: 1 hour)

### Keywords & Hashtags

Add keywords and hashtags to monitor:
- Keywords: Brand names, product names, campaign terms
- Hashtags: Trending topics, brand hashtags
- Organized by categories
- Separate tracking for keywords vs hashtags

## API Reference

### Authentication

All API requests require JWT token from Cognito:

```bash
# Get token (use Cognito SDK or Amplify in frontend)
TOKEN="<your-jwt-token>"

# Make API request
curl -H "Authorization: Bearer $TOKEN" \
  https://api.example.com/prod/dashboard/realtime
```

### Endpoints

**Dashboard APIs:**
- `GET /dashboard/realtime` - Real-time sentiment metrics
- `GET /dashboard/historical` - Historical trend data

**Alert APIs:**
- `GET /alerts` - List alerts
- `GET /alerts/{id}` - Get alert details
- `POST /alerts/{id}/acknowledge` - Acknowledge alert (Admin)
- `PUT /alerts/{id}/resolve` - Resolve alert (Admin)

**Insights APIs:**
- `GET /insights` - List insights
- `GET /insights/{id}` - Get insight details

**Chatbot API:**
- `POST /chatbot` - Send a message to the AI sentiment assistant; body: `{ "message": "...", "sessionId": "<optional-uuid>" }`; returns `{ "reply": "...", "sessionId": "..." }`
  - The agent supports short-term memory (STM) via AgentCore Memory when a `sessionId` is provided, enabling multi-turn conversations
  - Available agent tools: `query_recent_sentiment`, `query_sentiment_all_platforms`, `get_trending_topics`, `get_issue_breakdown`, `get_volume_patterns`, `get_recent_alerts`, `get_recent_insights`, `search_posts_by_keyword`, `compare_sentiment_periods`, `create_action`, `list_properties`, `list_property_people`, `list_actions`
  - The agent can list properties (brands) and people assigned to a property, enabling users to pick a property and assignee when creating action items from conversations
  - The agent can list and filter operations tasks by status (`pending`, `in-progress`, `completed`) or surface overdue items
**Actions APIs:**
- `GET /actions` - List actions
- `GET /actions/{id}` - Get action details

**Admin APIs** (Admin role required):
- `GET /admin/sources` - List sources
- `POST /admin/sources` - Create source
- `PUT /admin/sources/{sourceId}` - Update source
- `DELETE /admin/sources/{sourceId}` - Delete source
- `GET /admin/keywords` - List keywords
- `POST /admin/keywords` - Create keyword
- `DELETE /admin/keywords/{keywordId}` - Delete keyword
- `GET /admin/alert-config` - Get alert configuration
- `PUT /admin/alert-config` - Update alert configuration
- `GET /admin/credentials` - List credentials
- `GET /admin/platform-config` - Get platform configuration
- `PUT /admin/platform-config` - Update platform configuration
- `GET /admin/brand-config` - Get brand configuration
- `PUT /admin/brand-config` - Update brand configuration
- `POST /admin/brand-config/logo-upload` - Upload logo (base64, max 2MB)
- `GET /admin/table-config` - Get table configuration (demo mode)
- `GET /admin/brands` - List brands
- `GET /admin/people` - List people
- `GET /admin/users` - List all users with group membership (Admin or PowerUser); each user includes `username`, `email`, `name`, `customRole`, `status`, `enabled`, `groups`, `createdAt`, `lastModified`
- `POST /admin/users` - Create a user and assign to a group (`email`, `group` required; `name` and `customRole` optional; group must be one of `Admin`, `PowerUser`, `RegularUser`)
- `PUT /admin/users/{username}` - Update a user's attributes and/or group (`name`, `customRole`, and `group` are all optional; `group` must be one of `Admin`, `PowerUser`, `RegularUser`)
- `DELETE /admin/users/{username}` - Delete a user
- `GET /admin/tripadvisor/location-search?q=<query>` - Search TripAdvisor locations by name (returns locationId, name, address)

## Monitoring

### CloudWatch RUM (Optional)

The frontend supports CloudWatch RUM for real-time user experience monitoring (performance, errors, HTTP requests). To enable it, set `VITE_RUM_APP_ID` and `VITE_RUM_IDENTITY_POOL_ID` in your frontend `.env`. If either is blank, RUM is disabled automatically.

### CloudWatch Dashboards

Access dashboards in AWS Console:
- Main dashboard: `{ProjectName}-main-prod`
- Metrics: Lambda invocations, API requests, DynamoDB usage, alert counts

### CloudWatch Alarms

Configured alarms:
- High Lambda error rate (>5% in 5 minutes)
- High API latency (>3 seconds)
- DynamoDB throttling
- SQS dead letter queue messages

### Logs

View logs in CloudWatch:
- Lambda logs: `/aws/lambda/{ProjectName}-*`
- Application logs: `/aws/application/{ProjectName}/prod`
- Error logs: `/aws/application/{ProjectName}/prod/errors`
- Audit logs: `/aws/application/{ProjectName}/prod/audit`

## Performance

**Design Targets:**
- Throughput: ~1,000 posts/day
- Dashboard load: <3 seconds
- API response: <2 seconds (p95)
- Analysis latency: <5 minutes
- Alert delivery: <5 minutes (p95)
- Concurrent users: 10-50

**Optimization:**
- DynamoDB on-demand scaling
- Lambda concurrent execution limits
- API Gateway caching
- CloudFront CDN
- Efficient DynamoDB queries with GSIs

## Security

**Authentication & Authorization:**
- Cognito User Pool with JWT tokens
- Post-authentication trigger stamps `custom:last_login` on every successful sign-in (failures are logged but never block login)
- Role-based access control with three roles:
  - Admin: Full access to all configuration, user management, and alert management
  - PowerUser: Read-only access to admin endpoints (sources, keywords, alert config, platform config, user listing)
  - RegularUser: Read-only access to dashboards and alerts
- Session timeout: 24 hours
- Password policy: 12+ chars, mixed case, numbers, symbols

**Encryption:**
- At rest: DynamoDB, S3, Secrets Manager (AES-256)
- In transit: TLS 1.2+ for all communications
- Credentials: Stored in Secrets Manager, never logged

**Network Security:**
- HTTPS-only
- CloudFront with OAC for S3
- No public Lambda endpoints
- API Gateway with Cognito authorizer

**Audit:**
- All admin actions logged to CloudWatch
- User authentication events tracked
- API access logged

## Troubleshooting

### Dashboard Not Loading
- Check CloudFront distribution status
- Verify S3 bucket has files
- Clear browser cache
- Check browser console for errors

### No Data Collected
- Verify sources are enabled in admin panel
- Check Lambda function logs for errors
- Verify EventBridge Scheduler rule is enabled
- Check API credentials in Secrets Manager
- Confirm S3 scan results bucket is accessible (used by the analysis pipeline)

### Alerts Not Received
- Verify SNS topic subscriptions
- Check email spam folder
- Review alert configuration thresholds
- Check CloudWatch logs for alert detector

### API Errors
- Verify Cognito token is valid
- Check user has correct role
- Review CloudWatch logs
- Verify API Gateway deployment

### Common Error Messages

**"Access Denied"**
- User lacks required role (Admin, PowerUser, or RegularUser depending on endpoint)
- Token expired - re-authenticate

**"No sources configured"**
- Add sources through admin interface
- Verify sources are enabled

**"Rate limit exceeded"**
- Social media platform rate limit hit
- Check SQS queue for queued requests
- Adjust scraping intervals
- For Reddit specifically: the default ScrapingBee proxy is for demo purposes only — migrate to the official Reddit API with OAuth2 for production use. Ensure your approach complies with Reddit's Terms of Service and API usage policies

## Testing

Unit and integration tests are being rebuilt. Frontend tests:

```bash
cd frontend
npm test
```

## Data Transform (Anonymization)

The `cloudformation/lambda/data-transform/` module provides a Step Functions pipeline that anonymizes the AnalysisResults and Insights DynamoDB tables by replacing company references with generic names. It uses Amazon Bedrock (Claude Sonnet) to intelligently rewrite text fields.

**Pipeline steps:**
1. Scan Lambdas scan source tables and write item keys as JSONL to S3, which feeds the Step Functions distributed Map state `ItemReader` for parallel processing
2. Transform Lambdas process each item, rewriting text fields via Bedrock
3. Transformed items are written to separate destination tables

**Configuration:**

All brand configuration (company name, sub-brand aliases, and target brand name) is loaded at runtime from a DynamoDB Brand Configuration table — no brand-specific CloudFormation parameters are needed. The CloudFormation backend stack automatically sets `BRAND_CONFIG_TABLE` to the deployed brand-config table. The config is cached in-memory for 5 minutes.

- `BRAND_CONFIG_TABLE` — DynamoDB table name for brand configuration (set automatically by CloudFormation)
- `TARGET_COMPANY` — the replacement company name written into transformed output
- `KEYWORD_REPLACEMENTS_JSON` — JSON object mapping company-specific terms to generic equivalents (e.g. `{"BrandRewards":"Loyalty Program","PropTech":"PMS"}`)

**What gets anonymized:**
- Source company name (including plural forms, possessives, and partial matches) → configured target name
- Sub-brand names (from `SUB_BRANDS_JSON`) → `TARGET_BRAND_NAME` placeholder
- Company-specific terms (from `KEYWORD_REPLACEMENTS_JSON`) → generic equivalents
- Keywords and hashtags are anonymized with the same rules via direct string replacement

**Lambda functions:**
- `scan_keys.py` — scans AnalysisResults table, writes item keys to S3
- `scan_insights_keys.py` — scans Insights table, writes item keys to S3
- `transform_item.py` — transforms a single AnalysisResults item via Bedrock
- `transform_insight.py` — transforms a single Insights item via Bedrock

After deployment, start the state machine from the AWS Step Functions console or CLI.

## Scraper Workflow

The scraper workflow is a Step Functions state machine (`{ProjectName}-scraper-workflow-{Environment}`) that orchestrates on-demand scraping runs. The admin Lambda role has `states:StartExecution` permission to trigger it programmatically, in addition to the data transform pipeline.

The included Twitter, Reddit, and TripAdvisor integrations are provided as reference implementations. They demonstrate the data collection pattern and how posts flow through the analysis pipeline. Users are encouraged to adapt or replace these with API integrations that meet their specific platform requirements and comply with each platform's terms of service.

The scraper architecture is purpose-built to be modular. Each platform is a self-contained Lambda under `cloudformation/lambda/scrapers/`, and the orchestrator dispatches to them based on enabled sources in DynamoDB. To integrate with an internal system or another social media API, add a new scraper Lambda in its own subfolder, wire it into the Step Functions state machine in `backend.yaml`, and register sources through the admin interface. The orchestrator and analysis pipeline will pick it up automatically as long as the scraper writes to the `raw-posts` table in the expected format.

## Cost Estimation

**Monthly costs (~1,000 posts/day):**
- Lambda: ~$5
- DynamoDB: ~$10
- AWS Comprehend: ~$2
- Amazon Bedrock: ~$5
- CloudFront: ~$5
- Other (S3, SNS, SQS, etc): ~$5
- **Total: ~$30/month**

Costs scale with usage. Monitor with AWS Cost Explorer.

## Maintenance

### Data Retention
- DynamoDB: 90 days (TTL enabled)
- S3 Glacier: Automatic archival after 90 days
- CloudWatch Logs: 30-90 days retention

### Updates
- Lambda runtime updates: Monitor AWS deprecation notices
- Dependency updates: Run `npm audit` and `pip-audit` regularly
- Security patches: Apply promptly

### Backup
- DynamoDB: Point-in-time recovery enabled
- S3: Versioning enabled
- CloudFormation: Templates in version control

## Support

**Documentation:**
- API Reference: `docs/api-documentation.md`
- User Guide: `docs/user-guide.md`
- Admin Guide: `docs/admin-guide.md`
- Security Model: `docs/security-model.md`

**Issues:**
- Check CloudWatch logs
- Review troubleshooting section above
- Open GitHub issue with logs and error messages

## License

MIT-0 License - See LICENSE file

---

**Version:** 1.3  
**Last Updated:** 2026-03-27 

