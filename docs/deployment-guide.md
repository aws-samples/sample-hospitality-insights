# Hospitality Insights - Deployment Guide

## Overview

This guide provides instructions for deploying the Hospitality Insights serverless application to AWS using CloudFormation.

## Architecture Summary

The application consists of 6 modular CloudFormation stacks:

1. **Foundation Stack** - IAM roles, policies, and Secrets Manager
2. **Data Stack** - DynamoDB tables and S3 archival bucket
3. **Auth Stack** - Cognito User Pool and user groups
4. **Backend Stack** - Lambda functions, API Gateway, EventBridge, SNS
5. **Frontend Stack** - S3 bucket, CloudFront distribution, SSL certificate
6. **Monitoring Stack** - CloudWatch dashboards, alarms, X-Ray tracing
7. **Data Transform Stack** - Step Functions state machine for company-name anonymization via Bedrock

## Prerequisites

### AWS Account Requirements
- Active AWS account with administrative access
- AWS CLI installed and configured
- Python 3.14 runtime support in us-east-1 region

### Service Quotas
Ensure your AWS account has sufficient quotas for:
- Lambda functions (minimum 20)
- DynamoDB tables (minimum 12)
- DynamoDB tables for data transform (minimum 1 additional)
- API Gateway REST APIs (minimum 1)
- Cognito User Pools (minimum 1)
- SNS topics (minimum 3)
- CloudWatch alarms (minimum 5)

### Local Development Tools
- AWS CLI v2.x or higher
- Python 3.8+ (for testing)
- Git (for version control)

## Quick Start

### 1. Clone and Navigate
```bash
cd cloudformation
```

### 2. Configure Parameters
Edit environment-specific parameter files:
```bash
# Development environment
vi parameters/dev.json

# Staging environment
vi parameters/staging.json

# Production environment
vi parameters/prod.json
```

### 3. Validate Templates
```bash
./validate-templates.sh
```

### 4. Deploy All Stacks
```bash
# Deploy to development environment
./deploy-all.sh dev

# Deploy to staging environment
./deploy-all.sh staging

# Deploy to production environment
./deploy-all.sh prod
```

## Detailed Deployment Steps

### Step 1: Foundation Stack
Deploy IAM roles and Secrets Manager:
```bash
./deploy.sh foundation dev
```

**Resources Created:**
- 6 IAM roles (Scraper, Analysis, Alerts, API, Admin, Archival)
- IAM policies for service access
- S3 `PutObject`/`DeleteObject` permission on `{ProjectName}-frontend-{Environment}/logos/*` for logo management
- Secrets Manager placeholder

**Outputs:**
- ScraperLambdaRoleArn
- AnalysisLambdaRoleArn
- AlertsLambdaRoleArn
- APILambdaRoleArn
- AdminLambdaRoleArn
- ArchivalLambdaRoleArn

### Step 2: Data Stack
Deploy DynamoDB tables and S3 bucket:
```bash
./deploy.sh data dev
```

**Resources Created:**
- 12 DynamoDB tables (RawPosts, AnalysisResults, Alerts, Insights, Actions, Sources, Keywords, AlertConfig, BrandConfig, PlatformConfig, Brands, People)
- TTL configuration on RawPosts and AnalysisResults
- DynamoDB Streams on RawPosts and AnalysisResults
- Global Secondary Indexes for efficient querying
- S3 bucket for archival with Glacier lifecycle policy

**Outputs:**
- Table names and ARNs
- Stream ARNs
- Bucket name and ARN

### Step 3: Auth Stack
Deploy Cognito User Pool:
```bash
./deploy.sh auth dev
```

**Resources Created:**
- Cognito User Pool with password policies
- User groups (Admin, RegularUser)
- App client for authentication

**Outputs:**
- UserPoolId
- UserPoolArn
- UserPoolClientId

### Step 4: Backend Stack
Deploy Lambda functions and API Gateway:
```bash
./deploy.sh backend dev
```

**Resources Created:**
- Lambda functions for all business logic
- On-demand utility Lambda functions (e.g. `collect-location-ids` for collecting TripAdvisor location IDs to S3)
- API Gateway REST API with authorizer
- EventBridge rules for scheduled scraping
- SNS topics for alerts (high, medium, low priority)
- DynamoDB Stream event source mappings
- SQS queue for rate limiting

**Outputs:**
- API Gateway URL
- Lambda function ARNs
- SNS topic ARNs

### Step 5: Frontend Stack
Deploy S3 bucket and CloudFront:
```bash
./deploy.sh frontend dev
```

**Resources Created:**
- S3 bucket for static website hosting
- CloudFront distribution for CDN
- ACM certificate for HTTPS
- Origin Access Identity for S3 access

**Outputs:**
- S3 bucket name
- CloudFront distribution ID
- CloudFront domain name

### Step 6: Monitoring Stack
Deploy CloudWatch resources:
```bash
./deploy.sh monitoring dev
```

**Resources Created:**
- CloudWatch dashboard for metrics visualization
- CloudWatch alarms for error detection
- CloudWatch log groups for Lambda functions
- X-Ray tracing configuration
- Custom metrics for business KPIs

**Outputs:**
- Dashboard URL
- Alarm ARNs

### Step 7: Data Transform Stack (Optional)
Deploy the data anonymization pipeline:
```bash
./deploy.sh data-transform dev
```

This stack scans the AnalysisResults table, replaces company name references using Amazon Bedrock, and writes the transformed items to a new DynamoDB table.

**Parameters:**
- `TargetCompany`: Replacement company name (default: AnyCompany)
- Source company name is read from the Brand Configuration table at runtime

To override defaults:
```bash
aws cloudformation deploy \
  --template-file templates/data-transform.yaml \
  --stack-name {ProjectName}-data-transform-dev \
  --parameter-overrides Environment=dev TargetCompany=AnyCompany
```

**Resources Created:**
- DynamoDB table (`TransformedResults`) mirroring the AnalysisResults schema with GSIs
- Point-in-time recovery and server-side encryption enabled

**Outputs:**
- TransformedResults table name and ARN

## Post-Deployment Configuration

### 1. Create Admin User
```bash
aws cognito-idp admin-create-user \
  --user-pool-id <UserPoolId> \
  --username admin@example.com \
  --user-attributes Name=email,Value=admin@example.com \
  --temporary-password TempPassword123! \
  --message-action SUPPRESS

aws cognito-idp admin-add-user-to-group \
  --user-pool-id <UserPoolId> \
  --username admin@example.com \
  --group-name Admin
```

### 2. Configure Social Media Credentials
Store API credentials in Secrets Manager:
```bash
aws secretsmanager create-secret \
  --name {ProjectName}/dev/twitter-credentials \
  --secret-string '{"api_key":"your_key","api_secret":"your_secret","access_token":"your_token","access_token_secret":"your_token_secret"}'
```

### 3. Configure Alert Subscriptions
Subscribe to SNS topics for alerts:
```bash
# High priority alerts
aws sns subscribe \
  --topic-arn <HighPriorityTopicArn> \
  --protocol email \
  --notification-endpoint admin@example.com

# Medium priority alerts
aws sns subscribe \
  --topic-arn <MediumPriorityTopicArn> \
  --protocol email \
  --notification-endpoint team@example.com
```

### 4. Upload Frontend Assets
Build and upload frontend application:
```bash
# Build frontend (example for React)
cd frontend
npm run build

# Upload to S3
aws s3 sync build/ s3://<FrontendBucketName>/ --delete

# Invalidate CloudFront cache
aws cloudfront create-invalidation \
  --distribution-id <DistributionId> \
  --paths "/*"
```

## Verification

### 1. Check Stack Status
```bash
aws cloudformation describe-stacks \
  --stack-name {ProjectName}-foundation-dev \
  --query 'Stacks[0].StackStatus'
```

### 2. Test API Gateway
```bash
# Get API URL from stack outputs
API_URL=$(aws cloudformation describe-stacks \
  --stack-name {ProjectName}-backend-dev \
  --query 'Stacks[0].Outputs[?OutputKey==`ApiUrl`].OutputValue' \
  --output text)

# Test health endpoint
curl $API_URL/health
```

### 3. Verify DynamoDB Tables
```bash
aws dynamodb list-tables --query 'TableNames[?contains(@, `{ProjectName}`)]'
```

### 4. Check Lambda Functions
```bash
aws lambda list-functions --query 'Functions[?contains(FunctionName, `{ProjectName}`)].[FunctionName,Runtime]'
```

## Monitoring and Maintenance

### CloudWatch Dashboard
Access the dashboard:
```bash
# Get dashboard URL
aws cloudwatch get-dashboard \
  --dashboard-name {ProjectName}-dashboard-dev
```

### View Logs
```bash
# List log groups
aws logs describe-log-groups --log-group-name-prefix /aws/lambda/{ProjectName}

# Tail logs for a specific function
aws logs tail /aws/lambda/{ProjectName}-scraper-dev --follow
```

### Check Alarms
```bash
aws cloudwatch describe-alarms \
  --alarm-name-prefix {ProjectName}-dev
```

## Troubleshooting

### Stack Creation Failed
1. Check CloudFormation events:
```bash
aws cloudformation describe-stack-events \
  --stack-name {ProjectName}-foundation-dev \
  --max-items 10
```

2. Review error messages in the AWS Console
3. Verify IAM permissions
4. Check service quotas

### Lambda Function Errors
1. Check CloudWatch Logs:
```bash
aws logs tail /aws/lambda/{ProjectName}-scraper-dev --since 1h
```

2. Review X-Ray traces for performance issues
3. Verify IAM role permissions
4. Check environment variables

### DynamoDB Throttling
1. Check CloudWatch metrics for throttled requests
2. Consider switching to provisioned capacity
3. Review access patterns and optimize queries

### API Gateway 403 Errors
1. Verify Cognito token is valid
2. Check API Gateway authorizer configuration
3. Review IAM policies for Lambda execution role

## Rollback

### Rollback Single Stack
```bash
aws cloudformation rollback-stack \
  --stack-name {ProjectName}-backend-dev
```

### Delete All Stacks
Delete in reverse order to handle dependencies:
```bash
aws cloudformation delete-stack --stack-name {ProjectName}-monitoring-dev
aws cloudformation delete-stack --stack-name {ProjectName}-data-transform-dev
aws cloudformation delete-stack --stack-name {ProjectName}-frontend-dev
aws cloudformation delete-stack --stack-name {ProjectName}-backend-dev
aws cloudformation delete-stack --stack-name {ProjectName}-auth-dev
aws cloudformation delete-stack --stack-name {ProjectName}-data-dev
aws cloudformation delete-stack --stack-name {ProjectName}-foundation-dev
```

## Cost Optimization

### Development Environment
- Use on-demand DynamoDB pricing
- Set short TTL for test data (7 days)
- Delete stacks when not in use
- Use Lambda reserved concurrency limits

### Production Environment
- Consider DynamoDB reserved capacity for predictable workloads
- Enable S3 Intelligent-Tiering
- Use CloudWatch Logs retention policies
- Implement API Gateway caching

### Cost Monitoring
```bash
# Enable cost allocation tags
aws cloudformation update-stack \
  --stack-name {ProjectName}-foundation-dev \
  --use-previous-template \
  --tags Key=Environment,Value=dev Key=Project,Value={ProjectName} Key=CostCenter,Value=engineering
```

## Security Best Practices

1. **Rotate Credentials Regularly**
   - Enable automatic rotation for Secrets Manager secrets
   - Rotate Cognito User Pool app client secrets

2. **Enable CloudTrail**
   - Log all API calls for audit purposes
   - Store logs in dedicated S3 bucket

3. **Review IAM Policies**
   - Follow principle of least privilege
   - Remove unused permissions
   - Use IAM Access Analyzer

4. **Enable GuardDuty**
   - Monitor for suspicious activity
   - Configure SNS notifications for findings

5. **Encrypt Data**
   - All data encrypted at rest (DynamoDB, S3, Secrets Manager)
   - All data encrypted in transit (TLS 1.2+)

## Backup and Disaster Recovery

### DynamoDB Backups
Enable point-in-time recovery:
```bash
aws dynamodb update-continuous-backups \
  --table-name {ProjectName}-raw-posts-dev \
  --point-in-time-recovery-specification PointInTimeRecoveryEnabled=true
```

### S3 Versioning
Already enabled on archival bucket for data protection.

### CloudFormation Templates
Store templates in version control (Git) for disaster recovery.

## Support and Resources

- **AWS Documentation**: https://docs.aws.amazon.com/
- **CloudFormation User Guide**: https://docs.aws.amazon.com/cloudformation/
- **AWS Support**: https://console.aws.amazon.com/support/

## Appendix

### Parameter Reference

#### Foundation Stack Parameters
- `Environment`: dev, staging, or prod
- `ProjectName`: Configurable via CloudFormation parameter (default: hospitality-insights)

#### Data Stack Parameters
- `Environment`: dev, staging, or prod
- `ProjectName`: Configurable via CloudFormation parameter (default: hospitality-insights)
- `DataRetentionDays`: 90 (default)

#### Auth Stack Parameters
- `Environment`: dev, staging, or prod
- `ProjectName`: Configurable via CloudFormation parameter (default: hospitality-insights)
- `SessionTimeoutHours`: 24 (default) — user session timeout in hours
- `LoginUrl`: URL shown in Cognito invitation emails (e.g. your CloudFront domain). Defaults to empty string.

#### Backend Stack Parameters
- `Environment`: dev, staging, or prod
- `ProjectName`: Configurable via CloudFormation parameter (default: hospitality-insights)
- `LambdaRuntime`: python3.14 (default)

#### Data Transform Stack Parameters
- `Environment`: dev, staging, or prod
- `ProjectName`: Configurable via CloudFormation parameter (default: hospitality-insights)
- `TargetCompany`: Replacement company name (default: AnyCompany)
- Source company name is read from the Brand Configuration table at runtime

### Resource Naming Convention
All resources follow the pattern: `{ProjectName}-{ResourceType}-{Environment}`

Example: `{ProjectName}-raw-posts-dev`

### Tags
All resources are tagged with:
- `Environment`: dev/staging/prod
- `Project`: `{ProjectName}`
- `ManagedBy`: CloudFormation

---

**Version**: 1.0  
**Last Updated**: 2026-02-21  
**Maintained By**: DevOps Team
