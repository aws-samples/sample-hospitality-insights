import { useState, useEffect } from 'react';
import { setAuthTokens } from '../../services/api';
import './Auth.css';

const USER_POOL_CLIENT_ID = import.meta.env.VITE_USER_POOL_CLIENT_ID || '';
const AWS_REGION = import.meta.env.VITE_AWS_REGION || 'us-east-1';
const API_ENDPOINT = import.meta.env.VITE_API_ENDPOINT || '';
const REDIRECT_URI = `${window.location.origin}/callback`;

interface LoginFormProps {
  onSuccess: () => void;
}

export function LoginForm({ onSuccess }: LoginFormProps) {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [needsPasswordChange, setNeedsPasswordChange] = useState(false);
  const [showForgotPassword, setShowForgotPassword] = useState(false);
  const [resetCode, setResetCode] = useState('');
  const [resetStep, setResetStep] = useState<'request' | 'confirm'>('request');
  const [session, setSession] = useState('');
  const [ssoProvider, setSsoProvider] = useState<string | null>(null);
  const [cognitoDomain, setCognitoDomain] = useState<string | null>(null);

  useEffect(() => {
    if (!API_ENDPOINT) return;
    fetch(`${API_ENDPOINT}/sso-config`)
      .then(r => r.json())
      .then(data => {
        setSsoProvider(data.provider || null);
        setCognitoDomain(data.cognitoDomain || null);
      })
      .catch(() => {});
  }, []);

  const handleSSO = () => {
    if (!cognitoDomain || !ssoProvider) return;
    const authorizeUrl = `https://${cognitoDomain}.auth.${AWS_REGION}.amazoncognito.com/oauth2/authorize`
      + `?response_type=code`
      + `&client_id=${USER_POOL_CLIENT_ID}`
      + `&redirect_uri=${encodeURIComponent(REDIRECT_URI)}`
      + `&identity_provider=${ssoProvider}`
      + `&scope=aws.cognito.signin.user.admin+openid+email+profile`;
    window.location.href = authorizeUrl;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const response = await fetch(`https://cognito-idp.${AWS_REGION}.amazonaws.com/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-amz-json-1.1',
          'X-Amz-Target': 'AWSCognitoIdentityProviderService.InitiateAuth',
        },
        body: JSON.stringify({
          AuthFlow: 'USER_PASSWORD_AUTH',
          ClientId: USER_POOL_CLIENT_ID,
          AuthParameters: {
            USERNAME: username,
            PASSWORD: password,
          },
        }),
      });

      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Authentication failed');
      }
      
      if (data.ChallengeName === 'NEW_PASSWORD_REQUIRED') {
        setSession(data.Session || '');
        setNeedsPasswordChange(true);
      } else if (data.AuthenticationResult) {
        const idToken = data.AuthenticationResult.IdToken || '';
        const accessToken = data.AuthenticationResult.AccessToken || '';
        setAuthTokens(idToken, accessToken);
        onSuccess();
      } else {
        setError('Unexpected authentication response');
      }
    } catch (err: any) {
      console.error('Sign in error:', err);
      setError(err.message || 'Failed to sign in');
    } finally {
      setLoading(false);
    }
  };

  const handlePasswordChange = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match');
      return;
    }

    if (newPassword.length < 8) {
      setError('Password must be at least 8 characters');
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`https://cognito-idp.${AWS_REGION}.amazonaws.com/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-amz-json-1.1',
          'X-Amz-Target': 'AWSCognitoIdentityProviderService.RespondToAuthChallenge',
        },
        body: JSON.stringify({
          ChallengeName: 'NEW_PASSWORD_REQUIRED',
          ClientId: USER_POOL_CLIENT_ID,
          ChallengeResponses: {
            USERNAME: username,
            NEW_PASSWORD: newPassword,
          },
          Session: session,
        }),
      });

      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Password change failed');
      }
      
      if (data.AuthenticationResult) {
        const idToken = data.AuthenticationResult.IdToken || '';
        const accessToken = data.AuthenticationResult.AccessToken || '';
        setAuthTokens(idToken, accessToken);
        onSuccess();
      } else {
        setError('Password change incomplete. Please try again.');
      }
    } catch (err: any) {
      console.error('Password change error:', err);
      setError(err.message || 'Failed to change password');
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setLoading(true);

    try {
      const response = await fetch(`https://cognito-idp.${AWS_REGION}.amazonaws.com/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-amz-json-1.1',
          'X-Amz-Target': 'AWSCognitoIdentityProviderService.ForgotPassword',
        },
        body: JSON.stringify({
          ClientId: USER_POOL_CLIENT_ID,
          Username: username,
        }),
      });

      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Failed to send reset code');
      }
      
      setResetStep('confirm');
      setError('');
    } catch (err: any) {
      console.error('Forgot password error:', err);
      setError(err.message || 'Failed to send reset code');
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');

    if (newPassword !== confirmPassword) {
      setError('Passwords do not match');
      return;
    }

    if (newPassword.length < 8) {
      setError('Password must be at least 8 characters');
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`https://cognito-idp.${AWS_REGION}.amazonaws.com/`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/x-amz-json-1.1',
          'X-Amz-Target': 'AWSCognitoIdentityProviderService.ConfirmForgotPassword',
        },
        body: JSON.stringify({
          ClientId: USER_POOL_CLIENT_ID,
          Username: username,
          ConfirmationCode: resetCode,
          Password: newPassword,
        }),
      });

      const data = await response.json();
      
      if (!response.ok) {
        throw new Error(data.message || 'Failed to reset password');
      }
      
      // Reset form and go back to login
      setShowForgotPassword(false);
      setResetStep('request');
      setResetCode('');
      setNewPassword('');
      setConfirmPassword('');
      setError('');
      alert('Password reset successful! Please sign in with your new password.');
    } catch (err: any) {
      console.error('Confirm reset error:', err);
      setError(err.message || 'Failed to reset password');
    } finally {
      setLoading(false);
    }
  };

  if (showForgotPassword) {
    if (resetStep === 'request') {
      return (
        <div className="auth-container">
          <div className="auth-card">
            <h1>Hospitality Insights</h1>
            <h2>Reset Password</h2>
            <p className="info-message">Enter your username to receive a reset code via email.</p>
            
            <form onSubmit={handleForgotPassword} className="auth-form">
              <div className="form-group">
                <label htmlFor="username">Username</label>
                <input
                  id="username"
                  type="text"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                  disabled={loading}
                  autoComplete="username"
                />
              </div>

              {error && <div className="error-message">{error}</div>}

              <button type="submit" disabled={loading} className="btn-primary">
                {loading ? 'Sending...' : 'Send Reset Code'}
              </button>
              
              <button 
                type="button" 
                onClick={() => {
                  setShowForgotPassword(false);
                  setError('');
                }} 
                className="btn-secondary"
                disabled={loading}
              >
                Back to Sign In
              </button>
            </form>
          </div>
        </div>
      );
    } else {
      return (
        <div className="auth-container">
          <div className="auth-card">
            <h1>Hospitality Insights</h1>
            <h2>Reset Password</h2>
            <p className="info-message">Enter the code sent to your email and your new password.</p>
            
            <form onSubmit={handleConfirmReset} className="auth-form">
              <div className="form-group">
                <label htmlFor="resetCode">Reset Code</label>
                <input
                  id="resetCode"
                  type="text"
                  value={resetCode}
                  onChange={(e) => setResetCode(e.target.value)}
                  required
                  disabled={loading}
                  autoComplete="off"
                />
              </div>

              <div className="form-group">
                <label htmlFor="newPassword">New Password</label>
                <input
                  id="newPassword"
                  type="password"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                  disabled={loading}
                  autoComplete="new-password"
                  minLength={8}
                />
                <small>Minimum 8 characters</small>
              </div>

              <div className="form-group">
                <label htmlFor="confirmPassword">Confirm Password</label>
                <input
                  id="confirmPassword"
                  type="password"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                  disabled={loading}
                  autoComplete="new-password"
                  minLength={8}
                />
              </div>

              {error && <div className="error-message">{error}</div>}

              <button type="submit" disabled={loading} className="btn-primary">
                {loading ? 'Resetting...' : 'Reset Password'}
              </button>
              
              <button 
                type="button" 
                onClick={() => {
                  setShowForgotPassword(false);
                  setResetStep('request');
                  setResetCode('');
                  setNewPassword('');
                  setConfirmPassword('');
                  setError('');
                }} 
                className="btn-secondary"
                disabled={loading}
              >
                Back to Sign In
              </button>
            </form>
          </div>
        </div>
      );
    }
  }

  if (needsPasswordChange) {
    return (
      <div className="auth-container">
        <div className="auth-card">
          <h1>Hospitality Insights</h1>
          <h2>Change Password</h2>
          <p className="info-message">You must change your temporary password before continuing.</p>
          
          <form onSubmit={handlePasswordChange} className="auth-form">
            <div className="form-group">
              <label htmlFor="newPassword">New Password</label>
              <input
                id="newPassword"
                type="password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
                disabled={loading}
                autoComplete="new-password"
                minLength={8}
              />
              <small>Minimum 8 characters</small>
            </div>

            <div className="form-group">
              <label htmlFor="confirmPassword">Confirm Password</label>
              <input
                id="confirmPassword"
                type="password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
                disabled={loading}
                autoComplete="new-password"
                minLength={8}
              />
            </div>

            {error && <div className="error-message">{error}</div>}

            <button type="submit" disabled={loading} className="btn-primary">
              {loading ? 'Changing Password...' : 'Change Password'}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-container">
      <div className="auth-card">
        <h1>Hospitality Insights</h1>
        <h2>Sign In</h2>
        
        {cognitoDomain && ssoProvider && (
          <>
            <button onClick={handleSSO} className="btn-sso" type="button">
              Sign in with {ssoProvider}
            </button>
            <div className="auth-divider">
              <span>or</span>
            </div>
          </>
        )}

        <form onSubmit={handleSubmit} className="auth-form">
          <div className="form-group">
            <label htmlFor="username">Username</label>
            <input
              id="username"
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
              disabled={loading}
              autoComplete="username"
            />
          </div>

          <div className="form-group">
            <label htmlFor="password">Password</label>
            <input
              id="password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              disabled={loading}
              autoComplete="current-password"
            />
          </div>

          {error && <div className="error-message">{error}</div>}

          <button type="submit" disabled={loading} className="btn-primary">
            {loading ? 'Signing in...' : 'Sign In'}
          </button>
          
          <button 
            type="button" 
            onClick={() => {
              setShowForgotPassword(true);
              setError('');
            }} 
            className="btn-link"
            disabled={loading}
          >
            Forgot Password?
          </button>
        </form>
      </div>
    </div>
  );
}
