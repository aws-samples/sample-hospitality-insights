// Type definitions for Hospitality Insights

export type SentimentType = 'positive' | 'negative' | 'neutral';
export type IssueType = 'outage' | 'billing' | 'staff' | 'cleanliness' | 'noise' | 'amenities' | 'food' | 'value' | 'other' | 'none';
export type Platform = 'twitter' | 'reddit' | 'tripadvisor';
export type TimePeriod = '24h' | '7d' | '30d' | '90d';
export type AlertSeverity = 'low' | 'medium' | 'high';

export interface Sentiment {
  type: SentimentType;
  score: number;
  scores: {
    positive: number;
    negative: number;
    neutral: number;
    mixed: number;
  };
}

export interface IssueClassification {
  type: IssueType;
  score: number;
}

export interface Post {
  platform: Platform;
  sourceId: string;
  postId: string;
  commentId?: string;
  timestamp: number;
  content: string;
  author: string;
  url: string;
  metadata?: {
    likes?: number;
    shares?: number;
    comments?: number;
  };
}

export interface AnalysisResult extends Post {
  sentiment: Sentiment;
  issueClassification: IssueClassification;
  keywordMatches: string[];
  hashtagMatches: string[];
}

export interface PlatformMetrics {
  platform: Platform;
  totalPosts: number;
  sentimentDistribution: {
    positive: number;
    negative: number;
    neutral: number;
  };
  topKeywords: Array<{ keyword: string; count: number }>;
  topHashtags: Array<{ hashtag: string; count: number }>;
}

export interface RealtimeData {
  timestamp: number;
  platforms: PlatformMetrics[];
  recentAlerts: Alert[];
  trendingTopics: Array<{ topic: string; count: number; sentiment: SentimentType }>;
}

export interface HistoricalDataPoint {
  timestamp: number;
  platform: Platform;
  sentimentDistribution: {
    positive: number;
    negative: number;
    neutral: number;
  };
  count: number;
}

export interface HistoricalData {
  period: TimePeriod;
  dataPoints: HistoricalDataPoint[];
  posts: AnalysisResult[];
  totalPosts: number;
  hasMore: boolean;
}

export interface Alert {
  alertId: string;
  timestamp: number;
  platform: Platform;
  issueType: 'outage' | 'brand';
  severity: AlertSeverity;
  sentimentMetrics: {
    before: { positive: number; negative: number; neutral: number };
    after: { positive: number; negative: number; neutral: number };
  };
  samplePosts: Post[];
  recommendedActions: string[];
  status: 'new' | 'acknowledged' | 'resolved';
  notes: string[];
}

export interface DashboardFilters {
  platforms: Platform[];
  sentimentTypes: SentimentType[];
  keywords: string[];
  timePeriod: TimePeriod;
}

export interface User {
  username: string;
  email: string;
  role: 'Admin' | 'RegularUser';
}

// Admin types
export interface Source {
  sourceId: string;
  platform: Platform;
  type: 'api' | 'scraping';
  scrapingInterval: '1min' | '5min' | '15min' | '30min' | '1hour';
  enabled: boolean;
  status: string;
  url?: string;
  apiEndpoint?: string;
  credentialId?: string;
  subreddit?: string;
  hashtag?: string;
  locationId?: string;
  createdAt: number;
  updatedAt: number;
}

export interface Credential {
  credentialId: string;
  platform: string;
  credentialType: string;
  credentialValue: string;
  createdAt?: number;
  updatedAt?: number;
}

export interface Keyword {
  keywordId: string;
  type: 'keyword' | 'hashtag';
  value: string;
  category: string;
  enabled: boolean;
  matchCount: number;
  createdAt: number;
  updatedAt: number;
}

export interface BrandConfig {
  brandName: string;
  companyName: string;
  aliases: string[];
  appTitle?: string;
  logoUrl?: string;
  updatedAt?: number;
}

export interface AlertConfig {
  configId: string;
  name: string;
  enabled: boolean;
  threshold: {
    negativeSentimentPercentage: number;
    timeWindowMinutes: number;
    minimumPosts: number;
  };
  snsTopicArn?: string;
  createdAt: number;
  updatedAt: number;
}

export interface PlatformStatus {
  sourceId: string;
  platform: Platform;
  enabled: boolean;
  status: string;
  type: string;
  scrapingInterval: string;
  lastScrapedAt?: number;
  postsLast24h: number;
  hasCredentials: boolean;
  subreddit?: string;
  hashtag?: string;
  locationId?: string;
}


// Insights types
export interface PostInsight {
  postId: string;
  url: string;
  author: string;
  content: string;
  timestamp: number;
  platform: Platform;
  sentimentType: SentimentType;
  topic: string;
  insights: string[];
  recommendations: string[];
  commentCount: number;
}

// Insights summary for list view
export interface InsightSummary {
  postId: string;
  topic: string;
  contentPreview: string;
  author: string;
  platform: string;
  sentimentType: string;
  timestamp: number;
  commentCount: number;
  generatedAt: number;
  url: string;
}

// Full insight details
export interface InsightDetails {
  postId: string;
  url: string;
  author: string;
  content: string;
  timestamp: number;
  platform: string;
  sentimentType: string;
  topic: string;
  insights: string[];
  recommendations: string[];
  commentCount: number;
  generatedAt: number;
}

export interface InsightsGenerationRequest {
  startTime: number;
  endTime: number;
  sentiment?: string;
}

export interface InsightsGenerationResponse {
  executionArn: string;
  status: string;
  message: string;
}

export interface InsightsListResponse {
  insights: InsightSummary[];
  count: number;
  hasMore: boolean;
  nextKey?: string;
  totalCount?: number;
}

// Content Intelligence types
export interface KeywordRanking {
  keyword: string;
  total: number;
  positive: number;
  negative: number;
  neutral: number;
}

export interface IssueBreakdownPoint {
  timestamp: number;
  outage: number;
  billing: number;
  staff: number;
  cleanliness: number;
  noise: number;
  amenities: number;
  food: number;
  value: number;
  other: number;
  none: number;
}

export interface VolumeHeatmapCell {
  day: string;
  dayIndex: number;
  hour: number;
  count: number;
  negative: number;
  positive: number;
  neutral: number;
}

export interface KeywordTrendPoint {
  timestamp: number;
  count: number;
}

export interface KeywordTrendSeries {
  keyword: string;
  dataPoints: KeywordTrendPoint[];
}

export interface ContentIntelligenceData {
  periodHours: number;
  keywordRankings: KeywordRanking[];
  categoryBreakdown: IssueBreakdownPoint[];
  issueBreakdown: IssueBreakdownPoint[];
  volumeHeatmap: VolumeHeatmapCell[];
  keywordTrends?: KeywordTrendSeries[];
  locationBreakdown?: LocationBreakdownItem[];
}

export interface LocationBreakdownItem {
  location: string;
  total: number;
  positive: number;
  negative: number;
  neutral: number;
}

// Chatbot types
export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: number;
}

export interface ChatResponse {
  reply: string;
  sessionId: string;
}
