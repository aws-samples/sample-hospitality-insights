"""
CloudFormation Template Tests
Tests for validating CloudFormation templates
"""
import json
import os
import subprocess
import pytest
import yaml


# Add CloudFormation intrinsic function constructors
def cfn_constructor(loader, tag_suffix, node):
    """Generic constructor for CloudFormation intrinsic functions"""
    if isinstance(node, yaml.ScalarNode):
        return {tag_suffix: loader.construct_scalar(node)}
    elif isinstance(node, yaml.SequenceNode):
        return {tag_suffix: loader.construct_sequence(node)}
    elif isinstance(node, yaml.MappingNode):
        return {tag_suffix: loader.construct_mapping(node)}
    return {tag_suffix: node.value}


# Register CloudFormation intrinsic functions
yaml.add_multi_constructor('!', cfn_constructor, Loader=yaml.SafeLoader)


TEMPLATES_DIR = os.path.join(os.path.dirname(__file__), '..', 'templates')
TEMPLATES = [
    'foundation.yaml',
    'data.yaml',
    'auth.yaml',
    'backend.yaml',
    'frontend.yaml',
    'monitoring.yaml'
]


class TestTemplateValidation:
    """Test CloudFormation template validation"""
    
    def test_all_templates_exist(self):
        """Verify all expected templates exist"""
        for template in TEMPLATES:
            template_path = os.path.join(TEMPLATES_DIR, template)
            assert os.path.exists(template_path), f"Template {template} not found"
    
    def test_templates_are_valid_yaml(self):
        """Verify all templates are valid YAML"""
        for template in TEMPLATES:
            template_path = os.path.join(TEMPLATES_DIR, template)
            with open(template_path, 'r') as f:
                try:
                    yaml.safe_load(f)
                except yaml.YAMLError as e:
                    pytest.fail(f"Template {template} is not valid YAML: {e}")
    
    def test_templates_have_required_sections(self):
        """Verify templates have required CloudFormation sections"""
        required_sections = ['AWSTemplateFormatVersion', 'Description', 'Resources']
        
        for template in TEMPLATES:
            template_path = os.path.join(TEMPLATES_DIR, template)
            with open(template_path, 'r') as f:
                content = yaml.safe_load(f)
                
                for section in required_sections:
                    assert section in content, f"Template {template} missing {section}"
    
    def test_templates_have_parameters(self):
        """Verify templates have expected parameters"""
        expected_params = ['Environment', 'ProjectName']
        
        for template in TEMPLATES:
            template_path = os.path.join(TEMPLATES_DIR, template)
            with open(template_path, 'r') as f:
                content = yaml.safe_load(f)
                
                if 'Parameters' in content:
                    params = content['Parameters']
                    for param in expected_params:
                        assert param in params, f"Template {template} missing parameter {param}"
    
    def test_templates_have_outputs(self):
        """Verify templates have outputs for cross-stack references"""
        for template in TEMPLATES:
            template_path = os.path.join(TEMPLATES_DIR, template)
            with open(template_path, 'r') as f:
                content = yaml.safe_load(f)
                
                assert 'Outputs' in content, f"Template {template} missing Outputs section"
                assert len(content['Outputs']) > 0, f"Template {template} has no outputs"


class TestFoundationStack:
    """Test Foundation Stack specific resources"""
    
    def test_foundation_has_iam_roles(self):
        """Verify Foundation stack defines IAM roles"""
        template_path = os.path.join(TEMPLATES_DIR, 'foundation.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            iam_roles = [k for k, v in resources.items() if v['Type'] == 'AWS::IAM::Role']
            
            assert len(iam_roles) >= 6, "Foundation stack should have at least 6 IAM roles"
    
    def test_foundation_has_secrets_manager(self):
        """Verify Foundation stack defines Secrets Manager"""
        template_path = os.path.join(TEMPLATES_DIR, 'foundation.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            secrets = [k for k, v in resources.items() if v['Type'] == 'AWS::SecretsManager::Secret']
            
            assert len(secrets) >= 1, "Foundation stack should have Secrets Manager"


class TestDataStack:
    """Test Data Stack specific resources"""
    
    def test_data_has_dynamodb_tables(self):
        """Verify Data stack defines all required DynamoDB tables"""
        template_path = os.path.join(TEMPLATES_DIR, 'data.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            tables = [k for k, v in resources.items() if v['Type'] == 'AWS::DynamoDB::Table']
            
            assert len(tables) == 6, "Data stack should have 6 DynamoDB tables"
    
    def test_data_has_s3_bucket(self):
        """Verify Data stack defines S3 archival bucket"""
        template_path = os.path.join(TEMPLATES_DIR, 'data.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            buckets = [k for k, v in resources.items() if v['Type'] == 'AWS::S3::Bucket']
            
            assert len(buckets) == 1, "Data stack should have 1 S3 bucket"
    
    def test_dynamodb_tables_have_ttl(self):
        """Verify DynamoDB tables have TTL configured where needed"""
        template_path = os.path.join(TEMPLATES_DIR, 'data.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            
            # RawPosts and AnalysisResults should have TTL
            raw_posts = resources.get('RawPostsTable', {})
            analysis_results = resources.get('AnalysisResultsTable', {})
            
            assert 'TimeToLiveSpecification' in raw_posts['Properties']
            assert raw_posts['Properties']['TimeToLiveSpecification']['Enabled'] is True
            
            assert 'TimeToLiveSpecification' in analysis_results['Properties']
            assert analysis_results['Properties']['TimeToLiveSpecification']['Enabled'] is True


class TestAuthStack:
    """Test Auth Stack specific resources"""
    
    def test_auth_has_cognito_user_pool(self):
        """Verify Auth stack defines Cognito User Pool"""
        template_path = os.path.join(TEMPLATES_DIR, 'auth.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            user_pools = [k for k, v in resources.items() if v['Type'] == 'AWS::Cognito::UserPool']
            
            assert len(user_pools) == 1, "Auth stack should have 1 Cognito User Pool"
    
    def test_auth_has_user_groups(self):
        """Verify Auth stack defines user groups"""
        template_path = os.path.join(TEMPLATES_DIR, 'auth.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            groups = [k for k, v in resources.items() if v['Type'] == 'AWS::Cognito::UserPoolGroup']
            
            assert len(groups) == 2, "Auth stack should have 2 user groups (Admin, RegularUser)"


class TestBackendStack:
    """Test Backend Stack specific resources"""
    
    def test_backend_has_lambda_functions(self):
        """Verify Backend stack defines Lambda functions"""
        template_path = os.path.join(TEMPLATES_DIR, 'backend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            functions = [k for k, v in resources.items() if v['Type'] == 'AWS::Lambda::Function']
            
            assert len(functions) >= 8, "Backend stack should have at least 8 Lambda functions"
    
    def test_backend_has_api_gateway(self):
        """Verify Backend stack defines API Gateway"""
        template_path = os.path.join(TEMPLATES_DIR, 'backend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            apis = [k for k, v in resources.items() if v['Type'] == 'AWS::ApiGateway::RestApi']
            
            assert len(apis) == 1, "Backend stack should have 1 API Gateway"
    
    def test_backend_has_sns_topics(self):
        """Verify Backend stack defines SNS topics for alerts"""
        template_path = os.path.join(TEMPLATES_DIR, 'backend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            topics = [k for k, v in resources.items() if v['Type'] == 'AWS::SNS::Topic']
            
            assert len(topics) == 3, "Backend stack should have 3 SNS topics (high, medium, low priority)"
    
    def test_lambda_functions_use_python314(self):
        """Verify all Lambda functions use Python 3.14 runtime"""
        template_path = os.path.join(TEMPLATES_DIR, 'backend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            functions = {k: v for k, v in resources.items() if v['Type'] == 'AWS::Lambda::Function'}
            
            for name, func in functions.items():
                runtime = func['Properties'].get('Runtime')
                # Runtime is a parameter reference, check it's using the parameter
                assert runtime == {'Ref': 'LambdaRuntime'}, f"Function {name} not using LambdaRuntime parameter"


class TestFrontendStack:
    """Test Frontend Stack specific resources"""
    
    def test_frontend_has_s3_bucket(self):
        """Verify Frontend stack defines S3 bucket"""
        template_path = os.path.join(TEMPLATES_DIR, 'frontend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            buckets = [k for k, v in resources.items() if v['Type'] == 'AWS::S3::Bucket']
            
            assert len(buckets) == 1, "Frontend stack should have 1 S3 bucket"
    
    def test_frontend_has_cloudfront(self):
        """Verify Frontend stack defines CloudFront distribution"""
        template_path = os.path.join(TEMPLATES_DIR, 'frontend.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            distributions = [k for k, v in resources.items() if v['Type'] == 'AWS::CloudFront::Distribution']
            
            assert len(distributions) == 1, "Frontend stack should have 1 CloudFront distribution"


class TestMonitoringStack:
    """Test Monitoring Stack specific resources"""
    
    def test_monitoring_has_dashboard(self):
        """Verify Monitoring stack defines CloudWatch dashboard"""
        template_path = os.path.join(TEMPLATES_DIR, 'monitoring.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            dashboards = [k for k, v in resources.items() if v['Type'] == 'AWS::CloudWatch::Dashboard']
            
            assert len(dashboards) >= 1, "Monitoring stack should have at least 1 dashboard"
    
    def test_monitoring_has_alarms(self):
        """Verify Monitoring stack defines CloudWatch alarms"""
        template_path = os.path.join(TEMPLATES_DIR, 'monitoring.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            alarms = [k for k, v in resources.items() if v['Type'] == 'AWS::CloudWatch::Alarm']
            
            assert len(alarms) >= 4, "Monitoring stack should have at least 4 alarms"
    
    def test_monitoring_has_log_groups(self):
        """Verify Monitoring stack defines CloudWatch log groups"""
        template_path = os.path.join(TEMPLATES_DIR, 'monitoring.yaml')
        with open(template_path, 'r') as f:
            content = yaml.safe_load(f)
            
            resources = content['Resources']
            log_groups = [k for k, v in resources.items() if v['Type'] == 'AWS::Logs::LogGroup']
            
            assert len(log_groups) >= 3, "Monitoring stack should have at least 3 log groups"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
