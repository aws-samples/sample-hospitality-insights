// AWS Amplify Configuration
// These values should be replaced with actual values from CloudFormation outputs

export const awsConfig = {
  Auth: {
    Cognito: {
      userPoolId: import.meta.env.VITE_USER_POOL_ID || 'us-east-1_XXXXXXXXX',
      userPoolClientId: import.meta.env.VITE_USER_POOL_CLIENT_ID || 'XXXXXXXXXXXXXXXXXXXXXXXXXX',
      region: import.meta.env.VITE_AWS_REGION || 'us-east-1',
    }
  }
};
