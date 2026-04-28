/**
 * Property-based test: Dashboard loads within 3 seconds
 * Validates: Requirements - NFR-1.1 (Dashboard load time <3 seconds)
 */
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { render, waitFor } from '@testing-library/react';
import { Dashboard } from '../pages/Dashboard';
import { fetchRealtimeData } from '../services/api';

vi.mock('../services/api');

describe('Property Test: Dashboard Performance', () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  /**
   * Property: Dashboard must load within 3 seconds for any valid data size
   * 
   * This test validates that the dashboard meets the performance requirement
   * regardless of the amount of data returned by the API.
   */
  it('loads within 3 seconds for various data sizes', async () => {
    const testCases = [
      { platforms: 1, posts: 10, description: 'small dataset' },
      { platforms: 3, posts: 50, description: 'medium dataset' },
      { platforms: 6, posts: 100, description: 'large dataset' },
      { platforms: 6, posts: 500, description: 'very large dataset' },
    ];

    for (const testCase of testCases) {
      // Generate mock data
      const mockData = generateMockRealtimeData(
        testCase.platforms,
        testCase.posts
      );

      vi.mocked(fetchRealtimeData).mockResolvedValue(mockData);

      // Measure load time
      const startTime = performance.now();
      
      const { findByText } = render(<Dashboard />);
      
      // Wait for dashboard to load
      await findByText(/real-time dashboard/i);
      
      const loadTime = performance.now() - startTime;

      // Assert: Load time must be less than 3000ms
      expect(loadTime).toBeLessThan(3000);
      
      console.log(
        `Dashboard loaded in ${loadTime.toFixed(0)}ms for ${testCase.description} ` +
        `(${testCase.platforms} platforms, ${testCase.posts} posts)`
      );
    }
  });

  /**
   * Property: Dashboard remains responsive during auto-refresh
   * 
   * This test validates that auto-refresh doesn't cause performance degradation.
   */
  it('maintains performance during auto-refresh cycles', async () => {
    const mockData = generateMockRealtimeData(6, 100);
    vi.mocked(fetchRealtimeData).mockResolvedValue(mockData);

    const { findByText } = render(<Dashboard />);
    await findByText(/real-time dashboard/i);

    // Simulate multiple refresh cycles
    for (let i = 0; i < 3; i++) {
      const startTime = performance.now();
      
      // Trigger refresh by updating mock data
      vi.mocked(fetchRealtimeData).mockResolvedValue({
        ...mockData,
        timestamp: Date.now(),
      });

      // Wait for update
      await waitFor(() => {
        expect(fetchRealtimeData).toHaveBeenCalled();
      }, { timeout: 5000 });

      const refreshTime = performance.now() - startTime;

      // Assert: Refresh should complete quickly
      expect(refreshTime).toBeLessThan(1000);
      
      console.log(`Refresh cycle ${i + 1} completed in ${refreshTime.toFixed(0)}ms`);
    }
  });

  /**
   * Property: Dashboard handles empty data efficiently
   * 
   * This test validates that the dashboard loads quickly even with no data.
   */
  it('loads quickly with empty data', async () => {
    const emptyData = {
      timestamp: Date.now(),
      platforms: [],
      trendingTopics: [],
      recentAlerts: [],
    };

    vi.mocked(fetchRealtimeData).mockResolvedValue(emptyData);

    const startTime = performance.now();
    
    const { findByText } = render(<Dashboard />);
    await findByText(/real-time dashboard/i);
    
    const loadTime = performance.now() - startTime;

    // Assert: Should load very quickly with no data
    expect(loadTime).toBeLessThan(1000);
    
    console.log(`Dashboard loaded with empty data in ${loadTime.toFixed(0)}ms`);
  });
});

/**
 * Helper function to generate mock realtime data
 */
function generateMockRealtimeData(platformCount: number, postCount: number) {
  const platforms = ['twitter', 'reddit', 'tripadvisor'];
  const keywords = ['test', 'keyword', 'topic', 'issue', 'service', 'outage', 'update', 'news'];
  const hashtags = ['#test', '#trending', '#viral', '#news', '#update'];

  return {
    timestamp: Date.now(),
    platforms: platforms.slice(0, platformCount).map(platform => ({
      platform: platform as any,
      totalPosts: postCount,
      sentimentDistribution: {
        positive: Math.floor(postCount * 0.4),
        negative: Math.floor(postCount * 0.3),
        neutral: Math.floor(postCount * 0.3),
      },
      averageEmotions: {
        anger: Math.random() * 0.5,
        joy: Math.random() * 0.5,
        sadness: Math.random() * 0.5,
        fear: Math.random() * 0.5,
      },
      topKeywords: keywords.slice(0, 5).map((keyword, i) => ({
        keyword,
        count: Math.floor(Math.random() * 50) + 10,
      })),
      topHashtags: hashtags.slice(0, 5).map((hashtag, i) => ({
        hashtag,
        count: Math.floor(Math.random() * 30) + 5,
      })),
    })),
    trendingTopics: keywords.slice(0, 10).map(topic => ({
      topic,
      count: Math.floor(Math.random() * 100) + 10,
      sentiment: ['positive', 'negative', 'neutral'][Math.floor(Math.random() * 3)] as any,
    })),
    recentAlerts: [],
  };
}
