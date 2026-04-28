import type { RealtimeData, HistoricalData, Alert, TimePeriod, Platform, SentimentType, InsightsData, InsightsGenerationResponse, ContentIntelligenceData } from '../types';

const API_ENDPOINT = import.meta.env.VITE_API_ENDPOINT;

if (!API_ENDPOINT) {
  console.error('VITE_API_ENDPOINT is not defined!');
  console.error('Available env vars:', import.meta.env);
}

// Cache for API responses
interface CacheEntry<T> {
  data: T;
  timestamp: number;
}

const cache = new Map<string, CacheEntry<any>>();
const CACHE_DURATION = 30000; // 30 seconds

// Store tokens in localStorage for persistence across page refreshes
let cachedIdToken: string | null = null;
let cachedAccessToken: string | null = null;
let cachedUserEmail: string | null = null;
let cachedUserRole: string = 'RegularUser';

// Initialize from localStorage on module load
if (typeof window !== 'undefined') {
  cachedIdToken = localStorage.getItem('idToken');
  cachedAccessToken = localStorage.getItem('accessToken');
  cachedUserEmail = localStorage.getItem('userEmail');
  cachedUserRole = localStorage.getItem('userRole') || 'RegularUser';
}

export function setAuthTokens(idToken: string, accessToken: string) {
  cachedIdToken = idToken;
  cachedAccessToken = accessToken;
  
  // Decode ID token to extract email and group
  try {
    const payload = JSON.parse(atob(idToken.split('.')[1]));
    cachedUserEmail = payload.email || payload['cognito:username'] || 'User';
    const groups: string[] = payload['cognito:groups'] || [];
    cachedUserRole = groups.includes('Admin') ? 'Admin' : groups.includes('PowerUser') ? 'PowerUser' : 'RegularUser';
  } catch (e) {
    console.error('Failed to decode ID token:', e);
    cachedUserEmail = 'User';
    cachedUserRole = 'RegularUser';
  }
  
  // Persist to localStorage
  if (typeof window !== 'undefined') {
    localStorage.setItem('idToken', idToken);
    localStorage.setItem('accessToken', accessToken);
    localStorage.setItem('userEmail', cachedUserEmail);
    localStorage.setItem('userRole', cachedUserRole);
  }
}

export function clearAuthTokens() {
  cachedIdToken = null;
  cachedAccessToken = null;
  cachedUserEmail = null;
  cachedUserRole = 'RegularUser';
  
  // Clear from localStorage
  if (typeof window !== 'undefined') {
    localStorage.removeItem('idToken');
    localStorage.removeItem('accessToken');
    localStorage.removeItem('userEmail');
    localStorage.removeItem('userRole');
  }
}

export function getUserEmail(): string | null {
  return cachedUserEmail;
}

export function getUserRole(): string {
  return cachedUserRole;
}

async function getAuthHeaders(): Promise<HeadersInit> {
  if (!cachedIdToken) {
    // Redirect to login if no token
    window.location.href = '/login';
    throw new Error('No auth token available. Please log in.');
  }
  
  // Send raw ID token - API Gateway Cognito Authorizer expects this format
  return {
    'Content-Type': 'application/json',
    'Authorization': cachedIdToken,
  };
}

function handleAuthError(response: Response) {
  // Check for 401 Unauthorized or 403 Forbidden (token expired/invalid)
  if (response.status === 401 || response.status === 403) {
    console.log('Authentication token expired or invalid, redirecting to login');
    clearAuthTokens();
    window.location.href = '/login';
  }
}

function getCachedData<T>(key: string): T | null {
  const entry = cache.get(key);
  if (entry && Date.now() - entry.timestamp < CACHE_DURATION) {
    return entry.data;
  }
  cache.delete(key);
  return null;
}

function setCachedData<T>(key: string, data: T): void {
  cache.set(key, { data, timestamp: Date.now() });
}

export async function fetchRealtimeData(): Promise<RealtimeData> {
  const cacheKey = 'realtime';
  const cached = getCachedData<RealtimeData>(cacheKey);
  if (cached) {
    return cached;
  }

  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/dashboard/realtime`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch realtime data: ${response.statusText}`);
  }

  const data = await response.json();
  setCachedData(cacheKey, data);
  return data;
}

export async function fetchHistoricalData(
  period: TimePeriod,
  platforms?: Platform[],
  sentimentTypes?: SentimentType[],
  keywords?: string[],
  postsLimit?: number,
  postsOffset?: number
): Promise<HistoricalData> {
  const params = new URLSearchParams();
  params.append('period', period);
  
  if (platforms && platforms.length > 0) {
    params.append('platforms', platforms.join(','));
  }
  
  if (sentimentTypes && sentimentTypes.length > 0) {
    params.append('sentimentTypes', sentimentTypes.join(','));
  }
  
  if (keywords && keywords.length > 0) {
    params.append('keywords', keywords.join(','));
  }
  
  if (postsLimit !== undefined) {
    params.append('postsLimit', postsLimit.toString());
  }
  
  if (postsOffset !== undefined) {
    params.append('postsOffset', postsOffset.toString());
  }

  // Don't cache paginated requests
  const shouldCache = postsOffset === undefined || postsOffset === 0;
  const cacheKey = `historical-${period}-${platforms?.join(',')}-${sentimentTypes?.join(',')}-${keywords?.join(',')}`;
  
  if (shouldCache) {
    const cached = getCachedData<HistoricalData>(cacheKey);
    if (cached) {
      return cached;
    }
  }

  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/dashboard/historical?${params.toString()}`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch historical data: ${response.statusText}`);
  }

  const data = await response.json();
  
  if (shouldCache) {
    setCachedData(cacheKey, data);
  }
  return data;
}

export async function fetchAlerts(
  startDate?: number,
  endDate?: number,
  platform?: Platform,
  issueType?: 'outage' | 'brand',
  status?: string
): Promise<Alert[]> {
  const params = new URLSearchParams();
  
  if (startDate) {
    params.append('startTime', startDate.toString());
  }
  
  if (endDate) {
    params.append('endTime', endDate.toString());
  }
  
  if (platform) {
    params.append('platform', platform);
  }
  
  if (issueType) {
    params.append('issueType', issueType);
  }
  
  // Don't send status parameter to get all statuses
  // Backend defaults to 'new' only if status param is not provided
  if (status && status !== 'all') {
    params.append('status', status);
  }

  const headers = await getAuthHeaders();
  const url = `${API_ENDPOINT}/alerts?${params.toString()}`;
  
  const response = await fetch(url, {
    method: 'GET',
    headers,
  });

  handleAuthError(response);
  if (!response.ok) {
    throw new Error(`Failed to fetch alerts: ${response.status} ${response.statusText}`);
  }

  const data = await response.json();
  return data.alerts || [];
}

export async function resolveAlert(alertId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const url = `${API_ENDPOINT}/alerts/${encodeURIComponent(alertId)}`;
  
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      ...headers,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      status: 'resolved'
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to resolve alert: ${response.status} ${response.statusText}`);
  }
}

export async function acknowledgeAlert(alertId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const url = `${API_ENDPOINT}/alerts/${encodeURIComponent(alertId)}`;
  
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      ...headers,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      status: 'acknowledged'
    }),
  });

  if (!response.ok) {
    throw new Error(`Failed to acknowledge alert: ${response.status} ${response.statusText}`);
  }
}

export async function deleteAlert(alertId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const url = `${API_ENDPOINT}/alerts/${encodeURIComponent(alertId)}`;
  
  const response = await fetch(url, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to delete alert: ${response.status} ${response.statusText}`);
  }
}

export function clearCache(): void {
  cache.clear();
}

// Admin API functions
import type { Source, Credential, Keyword, BrandConfig, AlertConfig, PlatformStatus } from '../types';

// Sources Management
export async function fetchSources(): Promise<Source[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/sources`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch sources: ${response.statusText}`);
  }

  const data = await response.json();
  return data.sources || [];
}

export async function createSource(sourceData: Partial<Source>): Promise<Source> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/sources`, {
    method: 'POST',
    headers,
    body: JSON.stringify(sourceData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to create source');
  }

  return response.json();
}

export async function updateSource(sourceId: string, sourceData: Partial<Source>): Promise<Source> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/sources/${sourceId}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(sourceData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to update source');
  }

  return response.json();
}

export async function deleteSource(sourceId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/sources/${sourceId}`, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to delete source');
  }
}

export async function searchTripAdvisorLocations(query: string): Promise<{ locationId: string; name: string; address: string; apiEndpoint: string }[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/tripadvisor/location-search?q=${encodeURIComponent(query)}`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    throw new Error(error.error || 'Failed to search locations');
  }

  const data = await response.json();
  return data.results || [];
}

// Credentials Management
export async function fetchCredentials(): Promise<Credential[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/credentials`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch credentials: ${response.statusText}`);
  }

  const data = await response.json();
  return data.credentials || [];
}

export async function createCredential(credentialData: Partial<Credential>): Promise<Credential> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/credentials`, {
    method: 'POST',
    headers,
    body: JSON.stringify(credentialData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to create credential');
  }

  return response.json();
}

export async function updateCredential(credentialId: string, credentialData: Partial<Credential>): Promise<Credential> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/credentials/${credentialId}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(credentialData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to update credential');
  }

  return response.json();
}

export async function deleteCredential(credentialId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/credentials/${credentialId}`, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to delete credential');
  }
}

// Keywords Management
export async function fetchKeywords(type?: 'keyword' | 'hashtag'): Promise<Keyword[]> {
  const headers = await getAuthHeaders();
  const params = type ? `?type=${type}` : '';
  const response = await fetch(`${API_ENDPOINT}/admin/keywords${params}`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch keywords: ${response.statusText}`);
  }

  const data = await response.json();
  return data.keywords || [];
}

export async function createKeyword(keywordData: Partial<Keyword>): Promise<Keyword> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/keywords`, {
    method: 'POST',
    headers,
    body: JSON.stringify(keywordData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to create keyword');
  }

  return response.json();
}

export async function updateKeyword(keywordId: string, keywordData: Partial<Keyword>): Promise<Keyword> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/keywords/${keywordId}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(keywordData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to update keyword');
  }

  return response.json();
}

export async function deleteKeyword(keywordId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/keywords/${keywordId}`, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to delete keyword');
  }
}

// Brand Configuration
export async function fetchBrandConfig(): Promise<BrandConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/brand-config`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch brand config: ${response.statusText}`);
  }

  return response.json();
}

export async function updateBrandConfig(brandData: BrandConfig): Promise<BrandConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/brand-config`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(brandData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to update brand config');
  }

  return response.json();
}

export async function uploadLogo(file: File): Promise<{ key: string }> {
  const headers = await getAuthHeaders();
  const imageData = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = reader.result as string;
      // Strip the data URL prefix (e.g. "data:image/png;base64,")
      resolve(result.split(',')[1]);
    };
    reader.onerror = reject;
    reader.readAsDataURL(file);
  });

  const response = await fetch(`${API_ENDPOINT}/admin/brand-config/logo-upload`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ contentType: file.type, imageData }),
  });
  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to upload logo');
  }
  return response.json();
}

// Alert Configuration
export async function fetchAlertConfigs(): Promise<AlertConfig[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/alert-config`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch alert configs: ${response.statusText}`);
  }

  const data = await response.json();
  return data.configs || [];
}

export async function createAlertConfig(configData: Partial<AlertConfig>): Promise<AlertConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/alert-config`, {
    method: 'POST',
    headers,
    body: JSON.stringify(configData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to create alert config');
  }

  return response.json();
}

export async function updateAlertConfig(configId: string, configData: Partial<AlertConfig>): Promise<AlertConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/alert-config/${configId}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(configData),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to update alert config');
  }

  return response.json();
}

export async function deleteAlertConfig(configId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/alert-config/${configId}`, {
    method: 'DELETE',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to delete alert config');
  }
}

// Platform Configuration
export async function fetchPlatformStatuses(): Promise<PlatformStatus[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/platform-config`, {
    method: 'GET',
    headers,
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch platform statuses: ${response.statusText}`);
  }

  const data = await response.json();
  return data.platforms || [];
}

export async function enablePlatform(sourceId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/platform-config/${sourceId}/enable`, {
    method: 'PUT',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to enable platform');
  }
}

export async function disablePlatform(sourceId: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/platform-config/${sourceId}/disable`, {
    method: 'PUT',
    headers,
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || 'Failed to disable platform');
  }
}

export async function updatePlatformSubreddit(sourceId: string, value: string, field: 'subreddit' | 'hashtag' = 'subreddit'): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/platform-config/${sourceId}/${field}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify({ [field]: value }),
  });

  if (!response.ok) {
    const error = await response.json();
    throw new Error(error.message || `Failed to update ${field}`);
  }
}


// ============================================================================
// Insights API
// ============================================================================

export async function fetchContentIntelligence(hours: number = 24): Promise<ContentIntelligenceData> {
  const cacheKey = `content-intelligence-${hours}`;
  const cached = getCachedData<ContentIntelligenceData>(cacheKey);
  if (cached) return cached;

  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/dashboard/content-intelligence?hours=${hours}`, {
    method: 'GET',
    headers,
  });

  handleAuthError(response);
  if (!response.ok) {
    throw new Error(`Failed to fetch content intelligence: ${response.statusText}`);
  }

  const data = await response.json();
  setCachedData(cacheKey, data);
  return data;
}

export async function generateInsights(startTime: number, endTime: number, sentiment?: string): Promise<InsightsGenerationResponse> {
  const headers = await getAuthHeaders();
  const body: { startTime: number; endTime: number; sentiment?: string } = { startTime, endTime };
  if (sentiment) {
    body.sentiment = sentiment;
  }
  
  const response = await fetch(`${API_ENDPOINT}/insights`, {
    method: 'POST',
    headers,
    body: JSON.stringify(body)
  });

  if (!response.ok) {
    throw new Error('Failed to generate insights');
  }

  return response.json();
}

export async function fetchInsightDetails(postId: string): Promise<InsightDetails> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/insights/${postId}`, {
    method: 'GET',
    headers
  });

  if (!response.ok) {
    throw new Error('Failed to fetch insight details');
  }

  return response.json();
}

export async function listInsights(limit: number = 10, lastKey?: string, sentiment?: string, startTime?: number, endTime?: number): Promise<InsightsListResponse> {
  const headers = await getAuthHeaders();
  
  let url = `${API_ENDPOINT}/insights?limit=${limit}`;
  if (lastKey) {
    url += `&lastKey=${encodeURIComponent(lastKey)}`;
  }
  if (sentiment && sentiment !== 'all') {
    url += `&sentiment=${sentiment}`;
  }
  if (startTime && endTime) {
    url += `&startTime=${startTime}&endTime=${endTime}`;
  }
  
  const response = await fetch(url, {
    method: 'GET',
    headers
  });

  if (!response.ok) {
    throw new Error('Failed to list insights');
  }

  return response.json();
}

// ============================================================================
// Actions API
// ============================================================================

export interface Action {
  actionId: string;
  title: string;
  description: string;
  assignedTo: string;
  dueDate: number;
  status: 'pending' | 'in-progress' | 'completed';
  insightPostId: string;
  insightTopic: string;
  createdAt: number;
  updatedAt: number;
  completedAt?: number;
  notes?: Array<{
    id: string;
    text: string;
    createdAt: number;
    createdBy: string;
  }>;
}

export async function listActions(status?: string): Promise<Action[]> {
  const url = status 
    ? `${API_ENDPOINT}/actions?status=${status}`
    : `${API_ENDPOINT}/actions`;
  
  const response = await fetch(url, {
    method: 'GET',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch actions: ${response.statusText}`);
  }

  const data = await response.json();
  return data.actions || [];
}

export async function createAction(action: {
  title: string;
  description: string;
  assignedTo: string;
  dueDate: number;
  insightPostId: string;
  insightTopic: string;
}): Promise<Action> {
  const response = await fetch(`${API_ENDPOINT}/actions`, {
    method: 'POST',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(action),
  });

  if (!response.ok) {
    throw new Error(`Failed to create action: ${response.statusText}`);
  }

  const data = await response.json();
  return data.action;
}

export async function updateAction(actionId: string, updates: Partial<Action>): Promise<Action> {
  const response = await fetch(`${API_ENDPOINT}/actions/${actionId}`, {
    method: 'PUT',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(updates),
  });

  if (!response.ok) {
    throw new Error(`Failed to update action: ${response.statusText}`);
  }

  const data = await response.json();
  return data.action;
}

export async function deleteAction(actionId: string): Promise<void> {
  const response = await fetch(`${API_ENDPOINT}/actions/${actionId}`, {
    method: 'DELETE',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to delete action: ${response.statusText}`);
  }
}

export async function getAction(actionId: string): Promise<Action> {
  const response = await fetch(`${API_ENDPOINT}/actions/${actionId}`, {
    method: 'GET',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch action: ${response.statusText}`);
  }

  return await response.json();
}

// ============================================================================
// Brands API
// ============================================================================

export interface Brand {
  brandId: string;
  name: string;
  description: string;
  createdAt: number;
  updatedAt: number;
}

export async function listBrands(): Promise<Brand[]> {
  const response = await fetch(`${API_ENDPOINT}/admin/brands`, {
    method: 'GET',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch brands: ${response.statusText}`);
  }

  const data = await response.json();
  return data.brands || [];
}

export async function createBrand(brand: {
  name: string;
  description: string;
}): Promise<Brand> {
  const response = await fetch(`${API_ENDPOINT}/admin/brands`, {
    method: 'POST',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(brand),
  });

  if (!response.ok) {
    throw new Error(`Failed to create brand: ${response.statusText}`);
  }

  const data = await response.json();
  return data.brand;
}

export async function updateBrand(brandId: string, updates: Partial<Brand>): Promise<Brand> {
  const response = await fetch(`${API_ENDPOINT}/admin/brands/${brandId}`, {
    method: 'PUT',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(updates),
  });

  if (!response.ok) {
    throw new Error(`Failed to update brand: ${response.statusText}`);
  }

  const data = await response.json();
  return data.brand;
}

export async function deleteBrand(brandId: string): Promise<void> {
  const response = await fetch(`${API_ENDPOINT}/admin/brands/${brandId}`, {
    method: 'DELETE',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to delete brand: ${response.statusText}`);
  }
}

// ============================================================================
// People API
// ============================================================================

export interface Person {
  personId: string;
  name: string;
  email: string;
  role: string;
  brandId: string;
  createdAt: number;
  updatedAt: number;
}

export async function listPeople(brandId?: string): Promise<Person[]> {
  const url = brandId 
    ? `${API_ENDPOINT}/admin/people?brandId=${brandId}`
    : `${API_ENDPOINT}/admin/people`;
  
  const response = await fetch(url, {
    method: 'GET',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to fetch people: ${response.statusText}`);
  }

  const data = await response.json();
  return data.people || [];
}

export async function createPerson(person: {
  name: string;
  email: string;
  role: string;
  brandId: string;
}): Promise<Person> {
  const response = await fetch(`${API_ENDPOINT}/admin/people`, {
    method: 'POST',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(person),
  });

  if (!response.ok) {
    throw new Error(`Failed to create person: ${response.statusText}`);
  }

  const data = await response.json();
  return data.person;
}

export async function updatePerson(personId: string, updates: Partial<Person>): Promise<Person> {
  const response = await fetch(`${API_ENDPOINT}/admin/people/${personId}`, {
    method: 'PUT',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(updates),
  });

  if (!response.ok) {
    throw new Error(`Failed to update person: ${response.statusText}`);
  }

  const data = await response.json();
  return data.person;
}

export async function deletePerson(personId: string): Promise<void> {
  const response = await fetch(`${API_ENDPOINT}/admin/people/${personId}`, {
    method: 'DELETE',
    headers: {
      'Authorization': cachedIdToken || '',
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to delete person: ${response.statusText}`);
  }
}

// Table Config (Demo Mode)
export interface TableConfig {
  demoMode: boolean;
  analysisResultsTable: string;
  insightsTable: string;
}

export async function triggerScrubRun(): Promise<{ executionArn: string; status: string }> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/table-config`, {
    method: 'POST',
    headers,
  });
  if (!response.ok) throw new Error(`Failed to trigger scrub run: ${response.statusText}`);
  return response.json();
}

export async function triggerScraperRun(): Promise<{ executionArn: string; status: string }> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/platform-config`, {
    method: 'POST',
    headers,
  });
  if (!response.ok) throw new Error(`Failed to trigger scraper run: ${response.statusText}`);
  return response.json();
}

export async function fetchTableConfig(): Promise<TableConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/table-config`, {
    method: 'GET',
    headers,
  });
  if (!response.ok) throw new Error(`Failed to fetch table config: ${response.statusText}`);
  return response.json();
}

export async function updateTableConfig(config: Partial<TableConfig>): Promise<TableConfig> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/table-config`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(config),
  });
  if (!response.ok) throw new Error(`Failed to update table config: ${response.statusText}`);
  return response.json();
}

// ============================================================================
// User Management (Cognito)
// ============================================================================

export interface CognitoUser {
  username: string;
  email: string;
  name: string;
  customRole: string;
  lastLogin: string | null;
  status: string;
  enabled: boolean;
  groups: string[];
  createdAt: string | null;
  lastModified: string | null;
}

export async function listCognitoUsers(): Promise<CognitoUser[]> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/users`, { headers });
  if (!response.ok) throw new Error(`Failed to fetch users: ${response.statusText}`);
  const data = await response.json();
  return data.users;
}

export async function createCognitoUser(email: string, group: string, name?: string, customRole?: string): Promise<CognitoUser> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/users`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ email, group, name, customRole }),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.message || `Failed to create user: ${response.statusText}`);
  }
  const data = await response.json();
  return data.user;
}

export async function updateCognitoUser(username: string, updates: { name?: string; customRole?: string; group?: string }): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/users/${encodeURIComponent(username)}`, {
    method: 'PUT',
    headers,
    body: JSON.stringify(updates),
  });
  if (!response.ok) {
    const err = await response.json().catch(() => ({}));
    throw new Error(err.message || `Failed to update user: ${response.statusText}`);
  }
}


export async function deleteCognitoUser(username: string): Promise<void> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/admin/users/${encodeURIComponent(username)}`, {
    method: 'DELETE',
    headers,
  });
  if (!response.ok) throw new Error(`Failed to delete user: ${response.statusText}`);
}

// Chatbot (streaming via SSE)
export async function sendChatMessage(
  message: string,
  sessionId?: string,
  onChunk?: (text: string) => void
): Promise<{ reply: string; sessionId: string }> {
  const headers = await getAuthHeaders();
  const response = await fetch(`${API_ENDPOINT}/chatbot`, {
    method: 'POST',
    headers,
    body: JSON.stringify({ message, sessionId }),
  });

  handleAuthError(response);
  if (!response.ok) {
    // For non-streaming error responses, try to read as text first
    const text = await response.text().catch(() => '');
    let message = `Chat request failed: ${response.statusText}`;
    try {
      const err = JSON.parse(text);
      message = err.message || message;
    } catch {
      // Response might be SSE format
      const match = text.match(/"message"\s*:\s*"([^"]+)"/);
      if (match) message = match[1];
    }
    throw new Error(message);
  }

  const reader = response.body?.getReader();
  if (!reader) throw new Error('No response stream');

  const decoder = new TextDecoder();
  let resultSessionId = sessionId || '';
  let fullReply = '';
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    for (const line of lines) {
      if (!line.startsWith('data: ')) continue;
      const data = line.slice(6).trim();
      if (data === '[DONE]') continue;

      try {
        const parsed = JSON.parse(data);
        if (parsed.sessionId) resultSessionId = parsed.sessionId;
        if (parsed.error) throw new Error(parsed.message || 'Something went wrong.');
        if (parsed.chunk) {
          fullReply += parsed.chunk;
          onChunk?.(fullReply);
        }
      } catch (e) {
        if (e instanceof Error && e.message !== 'Unexpected token') throw e;
        // Ignore JSON parse errors on malformed chunks
      }
    }
  }

  return { reply: fullReply || 'No response received.', sessionId: resultSessionId };
}
