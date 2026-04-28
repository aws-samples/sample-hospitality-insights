import React from 'react';
import ReactDOM from 'react-dom/client';
import { AwsRum } from 'aws-rum-web';
import App from './App';

const RUM_APP_ID = import.meta.env.VITE_RUM_APP_ID || '';
const RUM_IDENTITY_POOL_ID = import.meta.env.VITE_RUM_IDENTITY_POOL_ID || '';
const AWS_REGION = import.meta.env.VITE_AWS_REGION || 'us-east-1';

if (RUM_APP_ID && RUM_IDENTITY_POOL_ID) {
  try {
    const awsRum = new AwsRum(
      RUM_APP_ID,
      '1.0.0',
      AWS_REGION,
      {
        sessionSampleRate: 1,
        identityPoolId: RUM_IDENTITY_POOL_ID,
        endpoint: `https://dataplane.rum.${AWS_REGION}.amazonaws.com`,
        telemetries: ['performance', 'errors', 'http'],
        allowCookies: true,
        enableXRay: true,
        signing: true,
      }
    );
  } catch (error) {
    console.error('CloudWatch RUM initialization failed:', error);
  }
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
);
