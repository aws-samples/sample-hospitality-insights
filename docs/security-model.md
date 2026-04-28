# Security Model Documentation

## Hospitality Insights - Security Architecture

This document describes the comprehensive security model for the Hospitality Insights application.

## 1. Authentication & Authorization

### 1.1 User Authentication

**Amazon Cognito User Pool Configuration**:
- Password policy:
  - Minimum length: 12 characters
  - Require uppercase letters
  - Require lowercase letters
  - Require numbers
  - Require special characters
- Account lockout: 5 failed attempts
- Session timeout: 24 hours
- MFA: Optional (recommended for admins)

**JWT Token Structure**:
```json
{
  "sub": "user-uuid",
  "email": "user@example.com",
  "cognito:groups": ["Admin"],
  "iat": 1708531200,
  "exp": 1708617600,
  "token_use": "id"
}
```

### 1.2 Role-Based Access Control (RBAC)

**Roles**:
1. **Admin Role**
   - Full access to all APIs
   - User management
   - Configuration management
   - Credential management
   - Alert configuration

2. **Regular User Role**
   - Read-only dashboard access
   - View alerts
   - View historical trends
   - No configuration access


**Authorization Matrix**:

| Endpoint | Admin | Regular User |
|----------|-------|--------------|
| GET /api/dashboard/realtime | ✓ | ✓ |
| GET /api/dashboard/historical | ✓ | ✓ |
| GET /api/alerts | ✓ | ✓ |
| POST/PUT/DELETE /api/admin/sources | ✓ | ✗ |
| POST/PUT/DELETE /api/admin/credentials | ✓ | ✗ |
| POST/PUT/DELETE /api/admin/keywords | ✓ | ✗ |
| GET/PUT /api/admin/brand | ✓ | ✗ |
| POST/PUT/DELETE /api/admin/alerts/config | ✓ | ✗ |
| POST/PUT/DELETE /api/admin/users | ✓ | ✗ |

**Enforcement Mechanism**:
```python
def check_admin_role(event):
    """Verify user has admin role from JWT token"""
    claims = event['requestContext']['authorizer']['claims']
    groups = claims.get('cognito:groups', [])
    
    if 'Admin' not in groups:
        return {
            'statusCode': 403,
            'body': json.dumps({'error': 'Forbidden: Admin access required'})
        }
    
    return None  # Authorization successful
```

## 2. Data Protection

### 2.1 Encryption at Rest

**DynamoDB Tables**:
- Encryption: AWS managed keys (SSE-DynamoDB)
- All tables encrypted by default
- No additional configuration required

**S3 Buckets**:
- Encryption: Server-Side Encryption (SSE-S3)
- Glacier storage class for archival
- Bucket policy enforces encryption

**Secrets Manager**:
- Encryption: AWS KMS managed keys
- Automatic key rotation available
- Access logged to CloudTrail

**CloudWatch Logs**:
- Encryption: AWS managed keys
- Log groups encrypted by default


### 2.2 Encryption in Transit

**TLS Configuration**:
- Minimum version: TLS 1.2
- Preferred version: TLS 1.3
- CloudFront enforces HTTPS
- API Gateway enforces HTTPS
- Certificate: AWS Certificate Manager (ACM)

**Internal Communication**:
- Lambda to DynamoDB: HTTPS (AWS SDK)
- Lambda to Secrets Manager: HTTPS (AWS SDK)
- Lambda to Comprehend/Bedrock: HTTPS (AWS SDK)
- All AWS service communication encrypted

### 2.3 Credential Management

**Storage**:
- Social media API credentials stored in AWS Secrets Manager
- Never stored in code, environment variables, or logs
- Access controlled via IAM policies
- Secrets are tagged with `{PROJECT_NAME}-credential` (derived from the `PROJECT_NAME` environment variable, defaults to `hospitality-insights`) to isolate credentials per project deployment

**Access Pattern**:
```python
def get_credentials(secret_id):
    """Securely retrieve credentials from Secrets Manager"""
    client = boto3.client('secretsmanager')
    
    try:
        response = client.get_secret_value(SecretId=secret_id)
        return json.loads(response['SecretString'])
    except Exception as e:
        # Never log the actual credentials
        logger.error(f"Failed to retrieve secret {secret_id}: {type(e).__name__}")
        raise
```

**Credential Masking**:
```python
def mask_credential(credential):
    """Mask credentials for display in UI"""
    if len(credential) <= 8:
        return '****'
    return credential[:4] + '****' + credential[-4:]
```

**Audit Logging**:
- All credential access logged to CloudWatch
- Includes: timestamp, user, action, secret ID
- Never includes actual credential values

## 3. IAM Policies

### 3.1 Lambda Execution Roles

**Scraper Lambda Role**:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:PutItem",
        "dynamodb:Query"
      ],
      "Resource": "arn:aws:dynamodb:*:*:table/RawPosts"
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:*:*:secret:social-media/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "sqs:SendMessage"
      ],
      "Resource": "arn:aws:sqs:*:*:rate-limit-queue"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "*"
    }
  ]
}
```


**Analysis Lambda Role**:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:Query"
      ],
      "Resource": [
        "arn:aws:dynamodb:*:*:table/AnalysisResults",
        "arn:aws:dynamodb:*:*:table/Keywords",
        "arn:aws:dynamodb:*:*:table/BrandConfig"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "comprehend:DetectSentiment",
        "comprehend:DetectDominantLanguage"
      ],
      "Resource": "*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "bedrock:InvokeModel"
      ],
      "Resource": "arn:aws:bedrock:*::foundation-model/anthropic.claude-sonnet-4-6*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "*"
    }
  ]
}
```

**Admin API Lambda Role**:
```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "dynamodb:GetItem",
        "dynamodb:PutItem",
        "dynamodb:UpdateItem",
        "dynamodb:DeleteItem",
        "dynamodb:Query",
        "dynamodb:Scan"
      ],
      "Resource": [
        "arn:aws:dynamodb:*:*:table/Sources",
        "arn:aws:dynamodb:*:*:table/Keywords",
        "arn:aws:dynamodb:*:*:table/AlertConfig",
        "arn:aws:dynamodb:*:*:table/BrandConfig",
        "arn:aws:dynamodb:*:*:table/PlatformConfig"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "secretsmanager:CreateSecret",
        "secretsmanager:UpdateSecret",
        "secretsmanager:DeleteSecret",
        "secretsmanager:GetSecretValue"
      ],
      "Resource": "arn:aws:secretsmanager:*:*:secret:social-media/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "cognito-idp:AdminCreateUser",
        "cognito-idp:AdminDeleteUser",
        "cognito-idp:AdminAddUserToGroup",
        "cognito-idp:AdminRemoveUserFromGroup"
      ],
      "Resource": "arn:aws:cognito-idp:*:*:userpool/*"
    },
    {
      "Effect": "Allow",
      "Action": [
        "states:StartExecution"
      ],
      "Resource": [
        "arn:aws:states:*:*:stateMachine:*-data-transform-*",
        "arn:aws:states:*:*:stateMachine:*-scraper-workflow-*"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:PutLogEvents"
      ],
      "Resource": "*"
    }
  ]
}
```

### 3.2 Principle of Least Privilege

Each Lambda function has:
- Only the permissions it needs
- Resource-specific ARNs (not wildcards where possible)
- No cross-function access
- Separate roles for different functions

## 4. Network Security

### 4.1 API Gateway Security

**Configuration**:
- HTTPS only (no HTTP)
- Cognito Authorizer on all protected endpoints
- Request validation enabled
- Throttling: 1000 requests/second per user
- Burst: 2000 requests

**CORS Configuration**:
```json
{
  "AllowOrigins": ["https://dashboard.example.com"],
  "AllowMethods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
  "AllowHeaders": ["Content-Type", "Authorization"],
  "MaxAge": 3600
}
```

### 4.2 CloudFront Security

**Configuration**:
- HTTPS only (redirect HTTP to HTTPS)
- TLS 1.2 minimum
- Origin Access Identity (OAI) for S3
- Geo-restriction: Optional
- WAF integration: Optional

**Security Headers**:
```
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Content-Security-Policy: default-src 'self'
```

### 4.3 VPC Configuration

**Note**: Lambda functions run in AWS-managed VPC by default
- No custom VPC required for this architecture
- All AWS service communication over AWS network
- No public internet exposure for Lambda functions

## 5. Input Validation & Sanitization

### 5.1 API Request Validation

**API Gateway Request Validation**:
```json
{
  "type": "object",
  "required": ["platform", "url"],
  "properties": {
    "platform": {
      "type": "string",
      "enum": ["twitter", "facebook", "instagram", "reddit", "linkedin", "tiktok"]
    },
    "url": {
      "type": "string",
      "pattern": "^https://.*"
    },
    "scrapingInterval": {
      "type": "string",
      "enum": ["1min", "5min", "15min", "30min", "1hour"]
    }
  }
}
```

### 5.2 Lambda Input Sanitization

```python
def sanitize_input(data):
    """Sanitize user input to prevent injection attacks"""
    # Remove HTML tags
    data = re.sub(r'<[^>]+>', '', data)
    
    # Remove SQL injection patterns
    data = re.sub(r'(;|--|\'|\"|\*|\/\*|\*\/)', '', data)
    
    # Limit length
    if len(data) > 1000:
        raise ValueError("Input too long")
    
    return data.strip()
```

### 5.3 DynamoDB Query Protection

```python
def safe_query(table, key_condition):
    """Prevent NoSQL injection in DynamoDB queries"""
    # Use parameterized queries only
    # Never concatenate user input into query strings
    
    response = table.query(
        KeyConditionExpression=Key('PK').eq(key_condition['pk']) & 
                               Key('SK').begins_with(key_condition['sk_prefix'])
    )
    
    return response['Items']
```

## 6. Logging & Monitoring

### 6.1 Audit Logging

**Events Logged**:
- User authentication (success/failure)
- User authorization (access granted/denied)
- Admin operations (create/update/delete)
- Credential access
- Configuration changes
- Alert generation
- Error conditions

**Log Format**:
```json
{
  "timestamp": "2026-02-21T14:30:00Z",
  "eventType": "ADMIN_OPERATION",
  "userId": "user-uuid",
  "userEmail": "admin@example.com",
  "action": "UPDATE_SOURCE",
  "resourceId": "source123",
  "result": "SUCCESS",
  "ipAddress": "203.0.113.42",
  "userAgent": "Mozilla/5.0..."
}
```

### 6.2 Security Monitoring

**CloudWatch Alarms**:
- Failed authentication attempts (>10 in 5 minutes)
- Unauthorized access attempts (>5 in 5 minutes)
- Unusual API call patterns
- High error rates
- Credential access spikes

**X-Ray Tracing**:
- Track request flow through system
- Identify security bottlenecks
- Detect anomalous patterns

## 7. Incident Response

### 7.1 Security Incident Detection

**Automated Detection**:
- CloudWatch alarms for security events
- GuardDuty integration (optional)
- CloudTrail monitoring
- Unusual access patterns

**Alert Routing**:
```
Security Event Detected
    ↓
CloudWatch Alarm
    ↓
SNS Topic (Security Team)
    ↓
Email/SMS to admins
```

### 7.2 Incident Response Procedures

**Steps**:
1. **Detection**: Automated alarm or manual report
2. **Assessment**: Review logs and traces
3. **Containment**: Disable compromised accounts/credentials
4. **Eradication**: Remove threat, patch vulnerabilities
5. **Recovery**: Restore normal operations
6. **Lessons Learned**: Update security controls

**Credential Compromise Response**:
```
1. Immediately rotate compromised credentials in Secrets Manager
2. Review CloudWatch logs for unauthorized access
3. Identify affected resources
4. Notify affected users
5. Update security controls
6. Document incident
```

## 8. Compliance & Best Practices

### 8.1 Security Best Practices

**Implemented**:
- ✓ Principle of least privilege (IAM)
- ✓ Defense in depth (multiple security layers)
- ✓ Encryption at rest and in transit
- ✓ Secure credential management
- ✓ Input validation and sanitization
- ✓ Audit logging
- ✓ Regular security monitoring
- ✓ Automated security testing

**Recommended**:
- Enable MFA for all admin accounts
- Implement AWS WAF for API Gateway
- Enable GuardDuty for threat detection
- Regular security audits
- Penetration testing
- Security training for admins

### 8.2 Data Privacy

**Personal Data Handling**:
- User emails stored in Cognito (encrypted)
- No PII collected from social media posts
- User data retention: As per Cognito configuration
- Data deletion: Admin can delete users

**Social Media Data**:
- Public posts only (no private data)
- 90-day retention policy
- Archival to S3 Glacier
- No sharing with third parties

## 9. Security Testing

### 9.1 Automated Security Tests

**Test Coverage**:
- Authentication bypass attempts
- Authorization escalation attempts
- SQL/NoSQL injection attempts
- XSS attempts
- CSRF protection
- Credential exposure checks
- Encryption verification

**Example Test**:
```python
def test_unauthorized_access():
    """Verify regular users cannot access admin endpoints"""
    # Create regular user token
    token = create_user_token(role='RegularUser')
    
    # Attempt to access admin endpoint
    response = requests.post(
        'https://api.example.com/admin/sources',
        headers={'Authorization': f'Bearer {token}'},
        json={'platform': 'twitter', 'url': 'https://twitter.com'}
    )
    
    # Should return 403 Forbidden
    assert response.status_code == 403
```

### 9.2 Penetration Testing

**Scope**:
- API endpoints
- Authentication mechanisms
- Authorization controls
- Input validation
- Credential management
- Session management

**Frequency**: Quarterly or after major changes

## 10. Security Checklist

**Pre-Deployment**:
- [ ] All Lambda functions have least-privilege IAM roles
- [ ] API Gateway has Cognito Authorizer configured
- [ ] CloudFront enforces HTTPS
- [ ] DynamoDB tables encrypted at rest
- [ ] S3 buckets encrypted at rest
- [ ] Secrets Manager configured for credentials
- [ ] CloudWatch logging enabled for all functions
- [ ] X-Ray tracing enabled
- [ ] Security tests passing
- [ ] Penetration testing completed

**Post-Deployment**:
- [ ] Monitor CloudWatch alarms
- [ ] Review audit logs regularly
- [ ] Rotate credentials periodically
- [ ] Update security patches
- [ ] Conduct security training
- [ ] Review access patterns
- [ ] Test incident response procedures

---

**Document Version**: 1.0  
**Last Updated**: 2026-02-21  
**Status**: Complete
