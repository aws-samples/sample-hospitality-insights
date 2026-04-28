"""
CloudFormation Stack Deployment Tests
Tests for validating stack deployment and resource creation

NOTE: These tests require AWS credentials and will create actual resources.
Run with: pytest test_deployment.py -v --env=dev

WARNING: These tests will incur AWS costs. Ensure you clean up resources after testing.
"""
import boto3
import json
import os
import pytest
import time
from botocore.exceptions import ClientError


# Test configuration
REGION = 'us-east-1'
PROJECT_NAME = os.environ.get('PROJECT_NAME', 'hospitality-insights')
STACKS = [
    'foundation',
    'data',
    'auth',
    'backend',
    'frontend',
    'monitoring'
]


def pytest_addoption(parser):
    """Add command line options"""
    parser.addoption(
        "--env",
        action="store",
        default="dev",
        help="Environment to test (dev, staging, prod)"
    )
    parser.addoption(
        "--skip-deploy",
        action="store_true",
        default=False,
        help="Skip deployment and only validate existing stacks"
    )


@pytest.fixture(scope="session")
def environment(request):
    """Get environment from command line"""
    return request.config.getoption("--env")


@pytest.fixture(scope="session")
def skip_deploy(request):
    """Get skip-deploy flag from command line"""
    return request.config.getoption("--skip-deploy")


@pytest.fixture(scope="session")
def cfn_client():
    """Create CloudFormation client"""
    return boto3.client('cloudformation', region_name=REGION)


@pytest.fixture(scope="session")
def dynamodb_client():
    """Create DynamoDB client"""
    return boto3.client('dynamodb', region_name=REGION)


@pytest.fixture(scope="session")
def s3_client():
    """Create S3 client"""
    return boto3.client('s3', region_name=REGION)


@pytest.fixture(scope="session")
def cognito_client():
    """Create Cognito client"""
    return boto3.client('cognito-idp', region_name=REGION)


@pytest.fixture(scope="session")
def iam_client():
    """Create IAM client"""
    return boto3.client('iam', region_name=REGION)


@pytest.fixture(scope="session")
def apigateway_client():
    """Create API Gateway client"""
    return boto3.client('apigateway', region_name=REGION)


@pytest.fixture(scope="session")
def sns_client():
    """Create SNS client"""
    return boto3.client('sns', region_name=REGION)


@pytest.fixture(scope="session")
def cloudwatch_client():
    """Create CloudWatch client"""
    return boto3.client('cloudwatch', region_name=REGION)


def get_stack_name(stack_type, environment):
    """Generate stack name"""
    return f"{PROJECT_NAME}-{stack_type}-{environment}"


def wait_for_stack(cfn_client, stack_name, expected_status='CREATE_COMPLETE', timeout=600):
    """Wait for stack to reach expected status"""
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        try:
            response = cfn_client.describe_stacks(StackName=stack_name)
            stack = response['Stacks'][0]
            status = stack['StackStatus']
            
            if status == expected_status:
                return True
            elif 'FAILED' in status or 'ROLLBACK' in status:
                raise Exception(f"Stack {stack_name} failed with status: {status}")
            
            time.sleep(10)
        except ClientError as e:
            if 'does not exist' in str(e):
                time.sleep(10)
            else:
                raise
    
    raise TimeoutError(f"Stack {stack_name} did not reach {expected_status} within {timeout} seconds")


class TestStackDeployment:
    """Test stack deployment"""
    
    @pytest.mark.skipif(
        os.getenv('SKIP_DEPLOYMENT_TESTS', 'true').lower() == 'true',
        reason="Deployment tests skipped (set SKIP_DEPLOYMENT_TESTS=false to run)"
    )
    def test_deploy_foundation_stack(self, cfn_client, environment, skip_deploy):
        """Test Foundation stack deployment"""
        if skip_deploy:
            pytest.skip("Skipping deployment (--skip-deploy flag set)")
        
        stack_name = get_stack_name('foundation', environment)
        template_path = os.path.join(os.path.dirname(__file__), '..', 'templates', 'foundation.yaml')
        params_path = os.path.join(os.path.dirname(__file__), '..', 'parameters', f'{environment}.json')
        
        with open(template_path, 'r') as f:
            template_body = f.read()
        
        with open(params_path, 'r') as f:
            parameters = json.load(f)
        
        # Create or update stack
        try:
            cfn_client.create_stack(
                StackName=stack_name,
                TemplateBody=template_body,
                Parameters=parameters,
                Capabilities=['CAPABILITY_NAMED_IAM']
            )
            wait_for_stack(cfn_client, stack_name, 'CREATE_COMPLETE')
        except ClientError as e:
            if 'AlreadyExists' in str(e):
                cfn_client.update_stack(
                    StackName=stack_name,
                    TemplateBody=template_body,
                    Parameters=parameters,
                    Capabilities=['CAPABILITY_NAMED_IAM']
                )
                wait_for_stack(cfn_client, stack_name, 'UPDATE_COMPLETE')
            else:
                raise
    
    @pytest.mark.skipif(
        os.getenv('SKIP_DEPLOYMENT_TESTS', 'true').lower() == 'true',
        reason="Deployment tests skipped"
    )
    def test_deploy_data_stack(self, cfn_client, environment, skip_deploy):
        """Test Data stack deployment"""
        if skip_deploy:
            pytest.skip("Skipping deployment")
        
        stack_name = get_stack_name('data', environment)
        template_path = os.path.join(os.path.dirname(__file__), '..', 'templates', 'data.yaml')
        params_path = os.path.join(os.path.dirname(__file__), '..', 'parameters', f'{environment}.json')
        
        with open(template_path, 'r') as f:
            template_body = f.read()
        
        with open(params_path, 'r') as f:
            parameters = json.load(f)
        
        try:
            cfn_client.create_stack(
                StackName=stack_name,
                TemplateBody=template_body,
                Parameters=parameters
            )
            wait_for_stack(cfn_client, stack_name, 'CREATE_COMPLETE')
        except ClientError as e:
            if 'AlreadyExists' in str(e):
                cfn_client.update_stack(
                    StackName=stack_name,
                    TemplateBody=template_body,
                    Parameters=parameters
                )
                wait_for_stack(cfn_client, stack_name, 'UPDATE_COMPLETE')
            else:
                raise


class TestResourceValidation:
    """Test that deployed resources are correctly configured"""
    
    def test_foundation_iam_roles_exist(self, iam_client, environment):
        """Verify IAM roles were created"""
        expected_roles = [
            f'{PROJECT_NAME}-scraper-lambda-role-{environment}',
            f'{PROJECT_NAME}-analysis-lambda-role-{environment}',
            f'{PROJECT_NAME}-alerts-lambda-role-{environment}',
            f'{PROJECT_NAME}-api-lambda-role-{environment}',
            f'{PROJECT_NAME}-admin-lambda-role-{environment}',
            f'{PROJECT_NAME}-archival-lambda-role-{environment}'
        ]
        
        for role_name in expected_roles:
            try:
                response = iam_client.get_role(RoleName=role_name)
                assert response['Role']['RoleName'] == role_name
            except ClientError as e:
                if 'NoSuchEntity' in str(e):
                    pytest.fail(f"IAM role {role_name} does not exist")
                raise
    
    def test_dynamodb_tables_exist(self, dynamodb_client, environment):
        """Verify DynamoDB tables were created"""
        expected_tables = [
            f'{PROJECT_NAME}-raw-posts-{environment}',
            f'{PROJECT_NAME}-analysis-results-{environment}',
            f'{PROJECT_NAME}-alerts-{environment}',
            f'{PROJECT_NAME}-sources-{environment}',
            f'{PROJECT_NAME}-keywords-{environment}',
            f'{PROJECT_NAME}-alert-config-{environment}'
        ]
        
        for table_name in expected_tables:
            try:
                response = dynamodb_client.describe_table(TableName=table_name)
                assert response['Table']['TableName'] == table_name
                assert response['Table']['TableStatus'] == 'ACTIVE'
            except ClientError as e:
                if 'ResourceNotFoundException' in str(e):
                    pytest.fail(f"DynamoDB table {table_name} does not exist")
                raise
    
    def test_dynamodb_tables_have_ttl(self, dynamodb_client, environment):
        """Verify TTL is enabled on appropriate tables"""
        tables_with_ttl = [
            f'{PROJECT_NAME}-raw-posts-{environment}',
            f'{PROJECT_NAME}-analysis-results-{environment}'
        ]
        
        for table_name in tables_with_ttl:
            response = dynamodb_client.describe_time_to_live(TableName=table_name)
            assert response['TimeToLiveDescription']['TimeToLiveStatus'] in ['ENABLED', 'ENABLING']
            assert response['TimeToLiveDescription']['AttributeName'] == 'ttl'
    
    def test_dynamodb_tables_have_streams(self, dynamodb_client, environment):
        """Verify DynamoDB Streams are enabled"""
        tables_with_streams = [
            f'{PROJECT_NAME}-raw-posts-{environment}',
            f'{PROJECT_NAME}-analysis-results-{environment}'
        ]
        
        for table_name in tables_with_streams:
            response = dynamodb_client.describe_table(TableName=table_name)
            assert 'StreamSpecification' in response['Table']
            assert response['Table']['StreamSpecification']['StreamEnabled'] is True
    
    def test_s3_archival_bucket_exists(self, s3_client, environment):
        """Verify S3 archival bucket was created"""
        bucket_name = f'{PROJECT_NAME}-archival-{environment}'
        
        try:
            response = s3_client.head_bucket(Bucket=bucket_name)
            assert response['ResponseMetadata']['HTTPStatusCode'] == 200
        except ClientError as e:
            if '404' in str(e):
                pytest.fail(f"S3 bucket {bucket_name} does not exist")
            raise
    
    def test_s3_bucket_encryption(self, s3_client, environment):
        """Verify S3 bucket has encryption enabled"""
        bucket_name = f'{PROJECT_NAME}-archival-{environment}'
        
        response = s3_client.get_bucket_encryption(Bucket=bucket_name)
        rules = response['ServerSideEncryptionConfiguration']['Rules']
        assert len(rules) > 0
        assert rules[0]['ApplyServerSideEncryptionByDefault']['SSEAlgorithm'] == 'AES256'
    
    def test_cognito_user_pool_exists(self, cognito_client, environment):
        """Verify Cognito User Pool was created"""
        # List user pools and find ours
        response = cognito_client.list_user_pools(MaxResults=60)
        pool_names = [pool['Name'] for pool in response['UserPools']]
        expected_name = f'{PROJECT_NAME}-user-pool-{environment}'
        
        assert expected_name in pool_names, f"Cognito User Pool {expected_name} not found"
    
    def test_sns_topics_exist(self, sns_client, environment):
        """Verify SNS topics were created"""
        response = sns_client.list_topics()
        topic_arns = [topic['TopicArn'] for topic in response['Topics']]
        
        expected_topics = [
            f'{PROJECT_NAME}-alerts-high-{environment}',
            f'{PROJECT_NAME}-alerts-medium-{environment}',
            f'{PROJECT_NAME}-alerts-low-{environment}'
        ]
        
        for topic_name in expected_topics:
            matching_topics = [arn for arn in topic_arns if topic_name in arn]
            assert len(matching_topics) > 0, f"SNS topic {topic_name} not found"
    
    def test_cloudwatch_dashboard_exists(self, cloudwatch_client, environment):
        """Verify CloudWatch dashboard was created"""
        dashboard_name = f'{PROJECT_NAME}-dashboard-{environment}'
        
        try:
            response = cloudwatch_client.get_dashboard(DashboardName=dashboard_name)
            assert response['DashboardName'] == dashboard_name
        except ClientError as e:
            if 'ResourceNotFound' in str(e):
                pytest.fail(f"CloudWatch dashboard {dashboard_name} does not exist")
            raise


class TestStackOutputs:
    """Test that stack outputs are correctly exported"""
    
    def test_foundation_stack_outputs(self, cfn_client, environment):
        """Verify Foundation stack has required outputs"""
        stack_name = get_stack_name('foundation', environment)
        
        response = cfn_client.describe_stacks(StackName=stack_name)
        outputs = response['Stacks'][0].get('Outputs', [])
        output_keys = [output['OutputKey'] for output in outputs]
        
        expected_outputs = [
            'ScraperLambdaRoleArn',
            'AnalysisLambdaRoleArn',
            'AlertsLambdaRoleArn',
            'APILambdaRoleArn',
            'AdminLambdaRoleArn',
            'ArchivalLambdaRoleArn'
        ]
        
        for expected in expected_outputs:
            assert expected in output_keys, f"Output {expected} not found in Foundation stack"
    
    def test_data_stack_outputs(self, cfn_client, environment):
        """Verify Data stack has required outputs"""
        stack_name = get_stack_name('data', environment)
        
        response = cfn_client.describe_stacks(StackName=stack_name)
        outputs = response['Stacks'][0].get('Outputs', [])
        output_keys = [output['OutputKey'] for output in outputs]
        
        expected_outputs = [
            'RawPostsTableName',
            'RawPostsTableStreamArn',
            'AnalysisResultsTableName',
            'AnalysisResultsTableStreamArn',
            'AlertsTableName',
            'ArchivalBucketName'
        ]
        
        for expected in expected_outputs:
            assert expected in output_keys, f"Output {expected} not found in Data stack"


class TestCleanup:
    """Test cleanup procedures"""
    
    @pytest.mark.skipif(
        os.getenv('SKIP_CLEANUP_TESTS', 'true').lower() == 'true',
        reason="Cleanup tests skipped (set SKIP_CLEANUP_TESTS=false to run)"
    )
    def test_delete_stacks(self, cfn_client, environment):
        """Delete all stacks in reverse order"""
        # Delete in reverse order to handle dependencies
        for stack_type in reversed(STACKS):
            stack_name = get_stack_name(stack_type, environment)
            
            try:
                cfn_client.delete_stack(StackName=stack_name)
                wait_for_stack(cfn_client, stack_name, 'DELETE_COMPLETE')
            except ClientError as e:
                if 'does not exist' in str(e):
                    continue
                raise


if __name__ == '__main__':
    pytest.main([__file__, '-v', '--env=dev'])
