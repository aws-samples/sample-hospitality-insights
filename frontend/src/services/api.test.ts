import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest';
import { fetchAuthSession } from 'aws-amplify/auth';
import { fetchRealtimeData, fetchHistoricalData, clearCache } from './api';

vi.mock('aws-amplify/auth');

global.fetch = vi.fn();

describe('API Service', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    clearCache();
    vi.mocked(fetchAuthSession).mockResolvedValue({
      tokens: {
        idToken: { toString: () => 'mock-token' }
      }
    } as any);
  });

  afterEach(() => {
    clearCache();
  });

  describe('fetchRealtimeData', () => {
    it('fetches realtime data successfully', async () => {
      const mockData = {
        timestamp: Date.now(),
        platforms: [],
        trendingTopics: [],
        recentAlerts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      const result = await fetchRealtimeData();

      expect(result).toEqual(mockData);
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('/api/dashboard/realtime'),
        expect.objectContaining({
          method: 'GET',
          headers: expect.objectContaining({
            'Authorization': 'Bearer mock-token'
          })
        })
      );
    });

    it('returns cached data on subsequent calls within cache duration', async () => {
      const mockData = {
        timestamp: Date.now(),
        platforms: [],
        trendingTopics: [],
        recentAlerts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      // First call
      await fetchRealtimeData();
      expect(fetch).toHaveBeenCalledTimes(1);

      // Second call (should use cache)
      await fetchRealtimeData();
      expect(fetch).toHaveBeenCalledTimes(1);
    });

    it('throws error on failed request', async () => {
      vi.mocked(fetch).mockResolvedValue({
        ok: false,
        statusText: 'Internal Server Error'
      } as Response);

      await expect(fetchRealtimeData()).rejects.toThrow('Failed to fetch realtime data');
    });
  });

  describe('fetchHistoricalData', () => {
    it('fetches historical data with filters', async () => {
      const mockData = {
        period: '7d',
        dataPoints: [],
        posts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      const result = await fetchHistoricalData(
        '7d',
        ['twitter', 'facebook'],
        ['positive', 'negative'],
        ['test']
      );

      expect(result).toEqual(mockData);
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('period=7d'),
        expect.any(Object)
      );
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('platforms=twitter,facebook'),
        expect.any(Object)
      );
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('sentimentTypes=positive,negative'),
        expect.any(Object)
      );
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('keywords=test'),
        expect.any(Object)
      );
    });

    it('fetches historical data without filters', async () => {
      const mockData = {
        period: '24h',
        dataPoints: [],
        posts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      const result = await fetchHistoricalData('24h');

      expect(result).toEqual(mockData);
      expect(fetch).toHaveBeenCalledWith(
        expect.stringContaining('period=24h'),
        expect.any(Object)
      );
    });

    it('caches historical data per unique query', async () => {
      const mockData = {
        period: '7d',
        dataPoints: [],
        posts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      // First call with specific filters
      await fetchHistoricalData('7d', ['twitter']);
      expect(fetch).toHaveBeenCalledTimes(1);

      // Second call with same filters (should use cache)
      await fetchHistoricalData('7d', ['twitter']);
      expect(fetch).toHaveBeenCalledTimes(1);

      // Third call with different filters (should not use cache)
      await fetchHistoricalData('7d', ['facebook']);
      expect(fetch).toHaveBeenCalledTimes(2);
    });
  });

  describe('clearCache', () => {
    it('clears all cached data', async () => {
      const mockData = {
        timestamp: Date.now(),
        platforms: [],
        trendingTopics: [],
        recentAlerts: []
      };

      vi.mocked(fetch).mockResolvedValue({
        ok: true,
        json: async () => mockData
      } as Response);

      // First call
      await fetchRealtimeData();
      expect(fetch).toHaveBeenCalledTimes(1);

      // Clear cache
      clearCache();

      // Second call (should fetch again)
      await fetchRealtimeData();
      expect(fetch).toHaveBeenCalledTimes(2);
    });
  });
});
