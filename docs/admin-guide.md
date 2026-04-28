# Admin Guide - Hospitality Insights

## Administrator Overview

This guide covers administrative functions for configuring and managing the Hospitality Insights system.

## Admin Access

### Logging In as Admin

1. Navigate to dashboard URL
2. Log in with admin credentials
3. Access admin panel via "Admin" menu

### Admin Permissions

Admins have full access to:
- User management
- Source configuration
- Credential management
- Keyword/hashtag management
- Brand configuration
- Alert configuration
- Platform configuration

## User Management

### Creating Users

1. Navigate to Admin → Users
2. Click "Add User"
3. Enter email address
4. Select role (Admin or Regular User)
5. Generate temporary password
6. Click "Create User"

User receives email with temporary password and must change it on first login.

### Assigning Roles

**Admin Role**:
- Full system access
- Configuration management
- User management

**Regular User Role**:
- Dashboard access (read-only)
- View alerts
- Export data

To change user role:
1. Navigate to Admin → Users
2. Find user in list
3. Click "Edit"
4. Select new role
5. Click "Save"

### Deleting Users

1. Navigate to Admin → Users
2. Find user in list
3. Click "Delete"
4. Confirm deletion

**Warning**: This action cannot be undone.

## Source Management

### Adding Social Media Sources

1. Navigate to Admin → Sources
2. Click "Add Source"
3. Select platform (Twitter, Facebook, Instagram, Reddit, LinkedIn, TikTok)
4. Configure source:
   - **Type**: API or Scraping
   - **Scraping Interval**: 1min, 5min, 15min, 30min, or 1hour
   - **Enabled**: Yes/No
   - **Credentials**: Optional (select from credential list)
5. For Reddit: Specify subreddit name
6. Click "Save"

### Editing Sources

1. Navigate to Admin → Sources
2. Find source in list
3. Click "Edit"
4. Update configuration
5. Click "Save"

Changes take effect on next scheduled scrape.

### Enabling/Disabling Sources

Toggle the "Enabled" switch for any source to start/stop scraping without deleting the configuration.

### Deleting Sources

1. Navigate to Admin → Sources
2. Find source in list
3. Click "Delete"
4. Confirm deletion

Historical data from this source is retained.

## Credential Management

### Adding API Credentials

1. Navigate to Admin → Credentials
2. Click "Add Credentials"
3. Select platform
4. Enter credentials:
   - API Key
   - API Secret
   - Access Token (if required)
   - Access Token Secret (if required)
5. Click "Save"

Credentials are encrypted and stored in AWS Secrets Manager.

### Security Best Practices

- Use read-only API credentials when possible
- Rotate credentials regularly
- Never share credentials
- Monitor credential usage in CloudWatch logs

### Updating Credentials

1. Navigate to Admin → Credentials
2. Find credential in list
3. Click "Edit"
4. Enter new credentials
5. Click "Save"

All sources using these credentials will use the new values on next scrape.

### Deleting Credentials

1. Navigate to Admin → Credentials
2. Find credential in list
3. Click "Delete"
4. Confirm deletion

**Warning**: Sources using these credentials will fail until new credentials are provided or switched to public scraping.

## Keyword & Hashtag Management

### Adding Keywords

1. Navigate to Admin → Keywords
2. Click "Add Keyword"
3. Enter keyword text
4. Select category (product, issue, campaign, etc.)
5. Enable/disable
6. Click "Save"

### Adding Hashtags

1. Navigate to Admin → Keywords
2. Click "Add Hashtag"
3. Enter hashtag (# prefix optional, will be added automatically)
4. Select category
5. Enable/disable
6. Click "Save"

### Keyword Categories

Organize keywords by category:
- **Product**: Product names, features
- **Issue**: Problem-related terms
- **Campaign**: Marketing campaign terms
- **Competitor**: Competitor mentions
- **Custom**: User-defined categories

### Viewing Match Statistics

Each keyword shows:
- Total match count
- Matches in last 24 hours
- Trend indicator

### Editing Keywords

1. Navigate to Admin → Keywords
2. Find keyword in list
3. Click "Edit"
4. Update configuration
5. Click "Save"

### Deleting Keywords

1. Navigate to Admin → Keywords
2. Find keyword in list
3. Click "Delete"
4. Confirm deletion

Historical matches are retained.

## Brand Configuration

### Setting Up Brand

1. Navigate to Admin → Brand
2. Enter brand name (primary name)
3. Enter company name (if different)
4. Add aliases:
   - Abbreviations
   - Common misspellings
   - Alternative names
5. Click "Save"

### Brand Matching

The system automatically matches:
- Exact brand name
- Company name
- All aliases
- Case-insensitive matching

### Updating Brand Configuration

1. Navigate to Admin → Brand
2. Update fields
3. Click "Save"

Changes take effect immediately for new analysis.

## Alert Configuration

### Configuring Alert Thresholds

1. Navigate to Admin → Alerts → Configuration
2. Select platform or create global config
3. Set thresholds:
   - **Negative Sentiment %**: Trigger when negative sentiment exceeds this percentage (0-100)
   - **Spike Multiplier**: Trigger when sentiment is X times baseline (1.0-10.0)
   - **Minimum Posts**: Require at least this many posts before alerting (1-1000)
4. Click "Save"

### Severity Rules

Configure severity levels:

**High Severity**:
- Negative sentiment >70%
- Spike multiplier >3.0x
- Routes to high-priority SNS topic

**Medium Severity**:
- Negative sentiment 60-70%
- Spike multiplier 2.5-3.0x
- Routes to medium-priority SNS topic

**Low Severity**:
- Negative sentiment 50-60%
- Spike multiplier 2.0-2.5x
- Routes to low-priority SNS topic

### Alert Routing

Configure SNS topics for each severity level:
1. Navigate to Admin → Alerts → Routing
2. Enter SNS topic ARN for each severity
3. Click "Save"

### Email Subscriptions

Subscribe users to alert topics:
1. Get SNS topic ARN from alert configuration
2. Use AWS Console or CLI to add email subscriptions
3. Users confirm subscription via email

Example CLI command:
```bash
aws sns subscribe \
  --topic-arn arn:aws:sns:us-east-1:123456789012:high-priority-alerts \
  --protocol email \
  --notification-endpoint user@example.com
```

### Testing Alerts

1. Navigate to Admin → Alerts → Test
2. Select platform and severity
3. Click "Send Test Alert"
4. Verify email delivery

## Platform Configuration

### Enabling/Disabling Platforms

1. Navigate to Admin → Platforms
2. Toggle platform status
3. Changes take effect immediately

### Platform-Specific Settings

**Reddit**:
- Specify subreddit name
- Multiple subreddits: Create separate sources

**Twitter/X**:
- Configure search queries
- Set rate limit handling

### Viewing Platform Statistics

Each platform shows:
- Total posts collected
- Posts today
- Last scrape timestamp
- Connection status
- Error count

### Troubleshooting Platform Issues

**Connection Errors**:
- Verify credentials
- Check API rate limits
- Review CloudWatch logs

**No Data Collected**:
- Verify platform is enabled
- Check source configuration
- Verify scraping interval

## Monitoring & Maintenance

### CloudWatch Dashboards

Access CloudWatch dashboards:
1. Log into AWS Console
2. Navigate to CloudWatch
3. Select "Dashboards"
4. Open "{ProjectName}-dashboard"

Key metrics:
- Scraping success rate
- Analysis latency
- Alert generation count
- API response times
- Error rates

### CloudWatch Alarms

Monitor system health via alarms:
- High error rate
- Scraping failures
- API latency
- DynamoDB throttling

Alarms send notifications to admin SNS topic.

### Viewing Logs

Access Lambda function logs:
1. Log into AWS Console
2. Navigate to CloudWatch Logs
3. Select log group (e.g., `/aws/lambda/{ProjectName}-scraper-twitter`)
4. View log streams

### Data Archival

System automatically archives data older than 90 days to S3 Glacier:
- Runs daily at 2 AM UTC
- Archives RawPosts and AnalysisResults
- Retains Alerts permanently

To retrieve archived data:
1. Log into AWS Console
2. Navigate to S3
3. Find archive bucket
4. Initiate Glacier retrieval (takes 3-5 hours)

## Best Practices

### Regular Maintenance

- Review user access monthly
- Rotate credentials quarterly
- Update keywords based on campaigns
- Monitor alert effectiveness
- Review platform statistics weekly

### Security

- Use strong passwords
- Enable MFA for admin accounts
- Audit credential access logs
- Review IAM permissions regularly
- Keep credentials up to date

### Performance

- Adjust scraping intervals based on needs
- Monitor DynamoDB capacity
- Review Lambda concurrency limits
- Optimize alert thresholds to reduce noise

### Cost Management

- Disable unused platforms
- Adjust scraping frequency
- Monitor AWS Comprehend usage
- Monitor Amazon Bedrock usage
- Review CloudWatch logs retention

## Troubleshooting

### Users Cannot Log In

- Verify user exists in Cognito
- Check user status (enabled/disabled)
- Reset password if needed
- Verify email address

### Scraping Failures

- Check credentials validity
- Verify API rate limits
- Review CloudWatch logs
- Check platform status

### No Alerts Generated

- Verify alert configuration
- Check threshold settings
- Verify SNS topic subscriptions
- Review analysis results

### Dashboard Performance Issues

- Check CloudFront cache
- Verify API Gateway throttling
- Review Lambda concurrency
- Check DynamoDB capacity

## Getting Help

- **CloudWatch Logs**: Review for detailed error messages
- **X-Ray Traces**: Analyze performance issues

---

**Document Version**: 1.0  
**Last Updated**: 2026-02-21
