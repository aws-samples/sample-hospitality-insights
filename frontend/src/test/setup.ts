import '@testing-library/jest-dom';
import { vi } from 'vitest';

// Mock AWS Amplify
vi.mock('aws-amplify/auth', () => ({
  signIn: vi.fn(),
  signOut: vi.fn(),
  getCurrentUser: vi.fn(),
  fetchAuthSession: vi.fn(),
}));

// Mock environment variables
vi.stubEnv('VITE_USER_POOL_ID', 'test-pool-id');
vi.stubEnv('VITE_USER_POOL_CLIENT_ID', 'test-client-id');
vi.stubEnv('VITE_AWS_REGION', 'us-east-1');
vi.stubEnv('VITE_API_ENDPOINT', 'https://test-api.example.com');
