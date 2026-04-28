import { useEffect, useState } from 'react';
import { fetchRealtimeData, fetchContentIntelligence } from '../services/api';
import { SentimentDistribution } from '../components/Dashboard/SentimentDistribution';
import { TrendingTopics } from '../components/Dashboard/TrendingTopics';
import { RecentAlerts } from '../components/Dashboard/RecentAlerts';
import { SentimentGauge } from '../components/Dashboard/SentimentGauge';
import { PlatformHealthCards } from '../components/Dashboard/PlatformHealthCards';
import { IssueBreakdownChart } from '../components/ContentIntelligence/IssueBreakdownChart';
import { DashboardSkeleton } from '../components/Skeleton/DashboardSkeleton';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import type { RealtimeData, IssueBreakdownPoint } from '../types';
import '../components/Dashboard/Dashboard.css';

const REFRESH_INTERVAL = 30000; // 30 seconds

export function Dashboard() {
  const [data, setData] = useState<RealtimeData | null>(null);
  const [categoryBreakdown, setCategoryBreakdown] = useState<IssueBreakdownPoint[]>([]);
  const [issueBreakdown, setIssueBreakdown] = useState<IssueBreakdownPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null);

  const loadData = async () => {
    try {
      setError(null);
      const [realtimeData, ci24Data] = await Promise.all([
        fetchRealtimeData(),
        fetchContentIntelligence(24),
      ]);
      setData(realtimeData);
      setCategoryBreakdown(ci24Data.categoryBreakdown);
      setIssueBreakdown(ci24Data.issueBreakdown);
      setLastUpdate(new Date());
    } catch (err: any) {
      setError(err.message || 'Failed to load dashboard data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    
    // Set up auto-refresh
    const interval = setInterval(loadData, REFRESH_INTERVAL);
    
    return () => clearInterval(interval);
  }, []);

  if (loading) {
    return <DashboardSkeleton />;
  }

  if (error) {
    return (
      <div className="dashboard-container">
        <div className="error-message">
          <strong>Error:</strong> {error}
        </div>
        <button onClick={loadData} className="btn-primary">
          Retry
        </button>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="dashboard-container">
        <p className="no-data">No data available</p>
      </div>
    );
  }

  return (
    <div className="dashboard-container">
      <div className="dashboard-header">
        <h1>Real-Time Dashboard <InfoPanel title="Real-Time Dashboard" description={"This is your at-a-glance view of brand sentiment across all monitored social media platforms. Data refreshes automatically every 30 seconds.\nThe Sentiment Distribution chart shows the breakdown of positive, negative, neutral, and mixed posts per platform (Twitter, Reddit, TripAdvisor) for the current monitoring window.\nThe Issue Breakdown chart categorizes negative posts by issue type — such as billing, cleanliness, staff, noise, food, value, amenities, and outages — so you can quickly identify what's driving dissatisfaction.\nThe Sentiment Gauge provides a single overall health score across all platforms, while Platform Health Cards show per-platform post volume and sentiment ratios.\nTrending Topics highlights the most-mentioned keywords and hashtags with their dominant sentiment. Recent Alerts surfaces the latest triggered alerts so you can act on spikes immediately.\nTo configure what gets monitored, go to Administration and set up your social media sources, keywords, and alert thresholds."} /></h1>
        <div className="refresh-info">
          <span className="refresh-indicator"></span>
          <span>
            Auto-refresh enabled • Last updated: {lastUpdate?.toLocaleTimeString()}
          </span>
        </div>
      </div>

      <div className="dashboard-grid">
        <SentimentDistribution platforms={data.platforms} />
      </div>

      <div className="dashboard-grid" style={{ gridTemplateColumns: '1fr' }}>
        <IssueBreakdownChart categoryBreakdown={categoryBreakdown} issueBreakdown={issueBreakdown} />
      </div>

      <div className="dashboard-grid">
        <SentimentGauge platforms={data.platforms} />
        <PlatformHealthCards platforms={data.platforms} />
      </div>

      <div className="dashboard-grid">
        <TrendingTopics topics={data.trendingTopics} />
        <RecentAlerts alerts={data.recentAlerts} />
      </div>
    </div>
  );
}
