// Authentication service - direct Cognito API calls with fetch

const USER_POOL_CLIENT_ID = import.meta.env.VITE_USER_POOL_CLIENT_ID || '';
const AWS_REGION = import.meta.env.VITE_AWS_REGION || 'us-east-1';
const COGNITO_ENDPOINT = `https://cognito-idp.${AWS_REGION}.amazonaws.com/`;

interface AuthTokens {
  idToken: string;
  accessToken: string;
  refreshToken: string;
}

let tokens: AuthTokens | null = null;

export async function signIn(username: string, password: string): Promise<{ needsPasswordChange: boolean; session?: string }> {
  const response = await fetch(COGNITO_ENDPOINT, {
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
    return { needsPasswordChange: true, session: data.Session };
  }
  
  if (data.AuthenticationResult) {
    tokens = {
      idToken: data.AuthenticationResult.IdToken,
      accessToken: data.AuthenticationResult.AccessToken,
      refreshToken: data.AuthenticationResult.RefreshToken,
    };
    return { needsPasswordChange: false };
  }
  
  throw new Error('Unexpected authentication response');
}

export async function changePassword(username: string, newPassword: string, session: string): Promise<void> {
  const response = await fetch(COGNITO_ENDPOINT, {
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
    tokens = {
      idToken: data.AuthenticationResult.IdToken,
      accessToken: data.AuthenticationResult.AccessToken,
      refreshToken: data.AuthenticationResult.RefreshToken,
    };
  } else {
    throw new Error('Password change incomplete');
  }
}

export function getIdToken(): string | null {
  return tokens?.idToken || null;
}

export function getUserEmail(): string {
  if (!tokens?.idToken) return 'User';
  
  try {
    const payload = JSON.parse(atob(tokens.idToken.split('.')[1]));
    return payload.email || payload['cognito:username'] || 'User';
  } catch (e) {
    return 'User';
  }
}

export function isAuthenticated(): boolean {
  return tokens !== null;
}

export function signOut(): void {
  tokens = null;
}
