#!/bin/bash

# Deploy frontend to S3 and invalidate CloudFront cache
# Usage: ./deploy.sh

set -e

# Configuration
PROJECT_NAME="hospitality-insights"
ENVIRONMENT="prod"
REGION="us-east-1"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Frontend Deployment${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo -e "${RED}ERROR: .env file not found${NC}"
    echo "Please run the backend deployment first or create .env manually"
    exit 1
fi

# Build the frontend
echo -e "${YELLOW}Building frontend...${NC}"
npm run build
echo -e "${GREEN}✓ Frontend built successfully${NC}"
echo ""

# Get CloudFormation outputs
echo -e "${YELLOW}Retrieving deployment information...${NC}"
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

echo -e "${GREEN}✓ Deployment information retrieved${NC}"
echo "  Frontend Bucket: ${FRONTEND_BUCKET}"
echo "  CloudFront Distribution: ${CLOUDFRONT_ID}"
echo "  Website URL: ${WEBSITE_URL}"
echo ""

# Upload to S3
echo -e "${YELLOW}Uploading files to S3...${NC}"
aws s3 sync dist/ "s3://${FRONTEND_BUCKET}/" --delete --region ${REGION}
echo -e "${GREEN}✓ Files uploaded to S3${NC}"
echo ""

# Invalidate CloudFront cache
echo -e "${YELLOW}Invalidating CloudFront cache...${NC}"
INVALIDATION_ID=$(aws cloudfront create-invalidation \
    --distribution-id ${CLOUDFRONT_ID} \
    --paths "/*" \
    --query 'Invalidation.Id' \
    --output text)

echo -e "${GREEN}✓ CloudFront invalidation created: ${INVALIDATION_ID}${NC}"
echo ""

# Display completion message
echo -e "${GREEN}========================================${NC}"
echo -e "${GREEN}Frontend Deployment Complete!${NC}"
echo -e "${GREEN}========================================${NC}"
echo ""
echo "Website URL: ${WEBSITE_URL}"
echo ""
echo "Note: CloudFront invalidation may take a few minutes to complete."
echo "You can check the status with:"
echo "  aws cloudfront get-invalidation --distribution-id ${CLOUDFRONT_ID} --id ${INVALIDATION_ID}"
echo ""
