import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { setAuthTokens } from '../../services/api';
import './Auth.css';

const USER_POOL_CLIENT_ID = import.meta.env.VITE_USER_POOL_CLIENT_ID || '';
const AWS_REGION = import.meta.env.VITE_AWS_REGION || 'us-east-1';
const API_ENDPOINT = import.meta.env.VITE_API_ENDPOINT || '';
const REDIRECT_URI = `${window.location.origin}/callback`;

interface OAuthCallbackProps {
  onSuccess: () => void;
}

export function OAuthCallback({ onSuccess }: OAuthCallbackProps) {
  const [error, setError] = useState('');
  const navigate = useNavigate();

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const code = params.get('code');
    const errorParam = params.get('error');
    const errorDesc = params.get('error_description');

    if (errorParam) {
      setError(errorDesc || errorParam);
      return;
    }

    if (!code) {
      setError('No authorization code received');
      return;
    }

    exchangeCodeForTokens(code);
  }, []);

  async function exchangeCodeForTokens(code: string) {
    try {
      // Fetch Cognito domain from SSO config endpoint
      let cognitoDomain = '';
      try {
        const ssoResp = await fetch(`${API_ENDPOINT}/sso-config`);
        const ssoData = await ssoResp.json();
        cognitoDomain = ssoData.cognitoDomain || '';
      } catch (e) {
        console.error('Failed to fetch SSO config:', e);
        setError('Unable to complete sign-in: SSO configuration unavailable');
        return;
      }

      if (!cognitoDomain) {
        setError('SSO is not configured');
        return;
      }

      const tokenUrl = `https://${cognitoDomain}.auth.${AWS_REGION}.amazoncognito.com/oauth2/token`;
      const response = await fetch(tokenUrl, {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({
          grant_type: 'authorization_code',
          client_id: USER_POOL_CLIENT_ID,
          code,
          redirect_uri: REDIRECT_URI,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.error_description || data.error || 'Token exchange failed');
      }

      setAuthTokens(data.id_token, data.access_token);

      // Record login time — federated logins don't trigger the post-auth Lambda.
      // This must complete before onSuccess()/navigate() unmount this component.
      try {
        const loginResp = await fetch(`https://cognito-idp.${AWS_REGION}.amazonaws.com/`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/x-amz-json-1.1',
            'X-Amz-Target': 'AWSCognitoIdentityProviderService.UpdateUserAttributes',
          },
          body: JSON.stringify({
            AccessToken: data.access_token,
            UserAttributes: [{
              Name: 'custom:last_login',
              Value: new Date().toISOString(),
            }],
          }),
        });
        if (!loginResp.ok) {
          const errBody = await loginResp.json().catch(() => ({}));
          console.error('UpdateUserAttributes failed:', loginResp.status, errBody);
        }
      } catch (e) {
        console.error('Failed to record login time:', e);
      }

      onSuccess();
      navigate('/', { replace: true });
    } catch (err: any) {
      console.error('OAuth callback error:', err);
      setError(err.message || 'Authentication failed');
    }
  }

  if (error) {
    return (
      <div className="auth-container">
        <div className="auth-card">
          <h1>Hospitality Insights</h1>
          <h2>Sign In Failed</h2>
          <div className="error-message">{error}</div>
          <button onClick={() => navigate('/login')} className="btn-primary" style={{ marginTop: '1rem' }}>
            Back to Sign In
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h1>Hospitality Insights</h1>
        <h2>Signing in...</h2>
      </div>
    </div>
  );
}
