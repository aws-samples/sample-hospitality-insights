#!/bin/bash
set -euo pipefail

# Deploy the AgentCore chatbot agent using ECR container image deployment.
# Requires: agentcore CLI, AWS CLI, Docker, and AWS credentials.

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
AGENT_NAME="${AGENT_NAME:-${PROJECT_NAME:-hospitality_insights}_chatbot_agent}"
AGENT_NAME="${AGENT_NAME//-/_}"
REGION="${AWS_DEFAULT_REGION:-us-east-1}"
LAMBDA_FUNCTION="${PROJECT_NAME:-hospitality-insights}-chatbot-api-${ENVIRONMENT:-prod}"

if [ -z "${AGENTCORE_EXECUTION_ROLE:-}" ]; then
    ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
    EXECUTION_ROLE="arn:aws:iam::${ACCOUNT_ID}:role/${PROJECT_NAME:-hospitality-insights}-agentcore-role-${ENVIRONMENT:-prod}"
else
    EXECUTION_ROLE="$AGENTCORE_EXECUTION_ROLE"
    ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
fi

ECR_REPO_NAME="${PROJECT_NAME:-hospitality-insights}-agentcore-${ENVIRONMENT:-prod}"
ECR_URI="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com/${ECR_REPO_NAME}"

echo "=== AgentCore Chatbot Agent Deployment ==="
echo "Agent:  $AGENT_NAME"
echo "Region: $REGION"
echo "ECR:    $ECR_URI"
echo "Role:   $EXECUTION_ROLE"

cd "$SCRIPT_DIR"

# --- Build and push Docker image to ECR ---
echo ""
echo "--- Authenticating to ECR ---"
aws ecr get-login-password --region "$REGION" | docker login --username AWS --password-stdin "${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com"

echo ""
echo "--- Creating ECR repository (if needed) ---"
aws ecr create-repository --repository-name "$ECR_REPO_NAME" --region "$REGION" || true

echo ""
echo "--- Building Docker image ---"
docker build -t "$ECR_REPO_NAME" .

echo ""
echo "--- Tagging and pushing image ---"
docker tag "$ECR_REPO_NAME:latest" "$ECR_URI:latest"
docker push "$ECR_URI:latest"

# --- Configure and deploy agent ---
agentcore configure \
    --entrypoint agent.py \
    --name "$AGENT_NAME" \
    --requirements-file requirements.txt \
    --deployment-type container_image \
    --region "$REGION" \
    --execution-role "$EXECUTION_ROLE" \
    --non-interactive

echo ""
echo "--- Deploying agent ---"
DEPLOY_OUTPUT=$(agentcore deploy \
    --auto-update-on-conflict \
    --image "$ECR_URI:latest" \
    --env "PROJECT_NAME=${PROJECT_NAME:-hospitality-insights}" \
    --env "ENVIRONMENT=${ENVIRONMENT:-prod}" \
    --env "BEDROCK_MODEL_ID=${BEDROCK_MODEL_ID:-us.anthropic.claude-sonnet-4-6}" 2>&1)
echo "$DEPLOY_OUTPUT"

# Extract ARN from deploy output
AGENT_ARN=$(echo "$DEPLOY_OUTPUT" | grep -o 'arn:aws:bedrock-agentcore:[^[:space:]]*' | head -1)

if [ -z "$AGENT_ARN" ]; then
    echo "ERROR: Could not extract agent ARN from deploy output"
    exit 1
fi

# Write ARN directly to the chatbot Lambda's environment variable
echo ""
echo "--- Updating Lambda env var ---"
CURRENT_ENV=$(aws lambda get-function-configuration \
    --function-name "$LAMBDA_FUNCTION" \
    --region "$REGION" \
    --query 'Environment.Variables' \
    --output json 2>/dev/null || echo '{}')

UPDATED_ENV=$(echo "$CURRENT_ENV" | python3 -c "
import sys, json
env = json.load(sys.stdin)
env['AGENT_RUNTIME_ARN'] = '$AGENT_ARN'
print(json.dumps({'Variables': env}))
")

aws lambda update-function-configuration \
    --function-name "$LAMBDA_FUNCTION" \
    --region "$REGION" \
    --environment "$UPDATED_ENV" \
    --no-cli-pager

echo "Set AGENT_RUNTIME_ARN=$AGENT_ARN on $LAMBDA_FUNCTION"

echo ""
echo "=== Deployment complete ==="
