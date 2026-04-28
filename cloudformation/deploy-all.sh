#!/bin/bash

# Deploy all CloudFormation stacks for Hospitality Insights
# Usage: ./deploy-all.sh

set -e

# Configuration
PROJECT_NAME="hospitality-insights"
ENVIRONMENT="prod"
REGION="us-east-1"
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
TEMPLATES_BUCKET="${PROJECT_NAME}-templates-${AWS_ACCOUNT_ID}-${ENVIRONMENT}"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Hospitality Insights${NC}"
echo -e "${GREEN}Complete Deployment Script${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check prerequisites
echo -e "${YELLOW}Checking prerequisites...${NC}"

if ! command -v aws &> /dev/null; then
    echo -e "${RED}ERROR: AWS CLI not found. Please install AWS CLI.${NC}"
    exit 1
fi

if ! command -v sam &> /dev/null; then
    echo -e "${RED}ERROR: SAM CLI not found. Please install SAM CLI.${NC}"
    exit 1
fi

echo -e "${GREEN}✓ Prerequisites check passed${NC}"
echo ""

# Create S3 bucket for templates if it doesn't exist
echo -e "${YELLOW}Step 1: Creating S3 bucket for templates...${NC}"
if aws s3 ls "s3://${TEMPLATES_BUCKET}" 2>&1 | grep -q 'NoSuchBucket'; then
    aws s3 mb "s3://${TEMPLATES_BUCKET}" --region ${REGION}
    echo -e "${GREEN}✓ Created S3 bucket: ${TEMPLATES_BUCKET}${NC}"
else
    echo -e "${GREEN}✓ S3 bucket already exists: ${TEMPLATES_BUCKET}${NC}"
fi
echo ""

# Upload nested templates to S3
echo -e "${YELLOW}Step 2: Uploading nested templates to S3...${NC}"
aws s3 cp templates/ "s3://${TEMPLATES_BUCKET}/templates/" --recursive --exclude "*" --include "*.yaml"
echo -e "${GREEN}✓ Templates uploaded${NC}"
echo ""

# Copy common directory to Lambda functions
echo -e "${YELLOW}Step 3: Copying common directory to Lambda functions...${NC}"
cd lambda
chmod +x copy-common.sh
./copy-common.sh
cd ..
echo -e "${GREEN}✓ Common directory copied${NC}"
echo ""

# Build and package Lambda functions
echo -e "${YELLOW}Step 4: Building Lambda functions with SAM...${NC}"
cd templates
sam build --template backend.yaml --build-dir ../sam-build
echo -e "${GREEN}✓ Lambda functions built${NC}"
echo ""

# Package backend template
echo -e "${YELLOW}Step 5: Packaging backend template...${NC}"
sam package \
    --template-file ../sam-build/template.yaml \
    --s3-bucket ${TEMPLATES_BUCKET} \
    --s3-prefix lambda-code \
    --output-template-file packaged-backend.yaml \
    --region ${REGION}

# Upload packaged backend template
aws s3 cp packaged-backend.yaml "s3://${TEMPLATES_BUCKET}/templates/backend.yaml"
echo -e "${GREEN}✓ Backend template packaged and uploaded${NC}"
echo ""

cd ..

# Deploy master stack
echo -e "${YELLOW}Step 6: Deploying master CloudFormation stack...${NC}"
aws cloudformation deploy \
    --template-file templates/master.yaml \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --parameter-overrides \
        Environment=${ENVIRONMENT} \
        ProjectName=${PROJECT_NAME} \
        ProjectTag=hospitality-insights \
        TemplatesBucketName=${TEMPLATES_BUCKET} \
        TemplatesBucketPrefix=templates \
        DataRetentionDays=90 \
        SessionTimeoutHours=24 \
        TargetCompany=AnyCompany \
        LoginUrl=${LOGIN_URL:-} \
        SSOProvider=${SSO_PROVIDER:-} \
        CognitoDomainPrefix=${COGNITO_DOMAIN_PREFIX:-} \
    --capabilities CAPABILITY_IAM CAPABILITY_NAMED_IAM CAPABILITY_AUTO_EXPAND \
    --region ${REGION}

echo -e "${GREEN}✓ Master stack deployed${NC}"
echo ""

# Get outputs
echo -e "${YELLOW}Step 7: Retrieving deployment outputs...${NC}"
USER_POOL_ID=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`UserPoolId`].OutputValue' \
    --output text \
    --region ${REGION})

USER_POOL_CLIENT_ID=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`UserPoolClientId`].OutputValue' \
    --output text \
    --region ${REGION})

API_ENDPOINT=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`RestAPIEndpoint`].OutputValue' \
    --output text \
    --region ${REGION})

FRONTEND_BUCKET=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`FrontendBucketName`].OutputValue' \
    --output text \
    --region ${REGION})

CLOUDFRONT_ID=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontDistributionId`].OutputValue' \
    --output text \
    --region ${REGION})

WEBSITE_URL=$(aws cloudformation describe-stacks \
    --stack-name ${PROJECT_NAME}-master-${ENVIRONMENT} \
    --query 'Stacks[0].Outputs[?OutputKey==`WebsiteURL`].OutputValue' \
    --output text \
    --region ${REGION})

echo -e "${GREEN}✓ Outputs retrieved${NC}"
echo ""

# Display deployment information
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo -e "${YELLOW}AWS Resources:${NC}"
echo "  User Pool ID: ${USER_POOL_ID}"
echo "  User Pool Client ID: ${USER_POOL_CLIENT_ID}"
echo "  API Endpoint: ${API_ENDPOINT}"
echo "  Frontend Bucket: ${FRONTEND_BUCKET}"
echo "  CloudFront Distribution: ${CLOUDFRONT_ID}"
echo "  Website URL: ${WEBSITE_URL}"
echo ""

# Save configuration for frontend
echo -e "${YELLOW}Step 8: Creating frontend configuration...${NC}"
cat > ../frontend/.env << EOF
VITE_USER_POOL_ID=${USER_POOL_ID}
VITE_USER_POOL_CLIENT_ID=${USER_POOL_CLIENT_ID}
VITE_API_ENDPOINT=${API_ENDPOINT}
VITE_AWS_REGION=${REGION}
VITE_RUM_APP_ID=${RUM_APP_ID:-}
VITE_RUM_IDENTITY_POOL_ID=${RUM_IDENTITY_POOL_ID:-}
EOF
echo -e "${GREEN}✓ Frontend .env file created${NC}"
echo ""

# Next steps
echo -e "${YELLOW}========================================${NC}"
echo -e "${YELLOW}Next Steps:${NC}"
echo -e "${YELLOW}========================================${NC}"
echo ""
echo "1. Deploy Frontend:"
echo "   cd ../frontend"
echo "   npm install"
echo "   npm run build"
echo "   ./deploy.sh"
echo ""
echo "2. Create Admin User:"
echo "   aws cognito-idp admin-create-user \\"
echo "     --user-pool-id ${USER_POOL_ID} \\"
echo "     --username admin@example.com \\"
echo "     --user-attributes Name=email,Value=admin@example.com Name=email_verified,Value=true \\"
echo "     --temporary-password 'TempPassword123!' \\"
echo "     --region ${REGION}"
echo ""
echo "   aws cognito-idp admin-add-user-to-group \\"
echo "     --user-pool-id ${USER_POOL_ID} \\"
echo "     --username admin@example.com \\"
echo "     --group-name Admin \\"
echo "     --region ${REGION}"
echo ""
echo "3. Access Dashboard:"
echo "   ${WEBSITE_URL}"
echo ""
echo -e "${GREEN}Deployment script completed successfully!${NC}"
