import { useEffect, useState } from 'react';
import { fetchContentIntelligence } from '../services/api';
import { KeywordRankings } from '../components/ContentIntelligence/KeywordRankings';
import { IssueBreakdownChart } from '../components/ContentIntelligence/IssueBreakdownChart';
import { KeywordSentimentBar } from '../components/ContentIntelligence/KeywordSentimentBar';
import { KeywordTrendChart } from '../components/ContentIntelligence/KeywordTrendChart';
import { LocationBreakdown } from '../components/ContentIntelligence/LocationBreakdown';
import { VolumeHeatmap } from '../components/Dashboard/VolumeHeatmap';
import { SentimentHeatmap } from '../components/ContentIntelligence/SentimentHeatmap';
import { ContentIntelligenceSkeleton } from '../components/Skeleton/ContentIntelligenceSkeleton';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import type { ContentIntelligenceData } from '../types';
import './ContentIntelligence.css';

const PERIOD_OPTIONS = [
  { label: 'Last 24h', value: 24 },
  { label: 'Last 48h', value: 48 },
  { label: 'Last 7d', value: 168 },
];

export function ContentIntelligence() {
  const [data, setData] = useState<ContentIntelligenceData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hours, setHours] = useState(24);

  const load = async (h: number) => {
    setLoading(true);
    setError(null);
    try {
      const periodData = await fetchContentIntelligence(h);
      setData(periodData);
    } catch (err: any) {
      setError(err.message || 'Failed to load content intelligence data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(hours); }, [hours]);

  return (
    <div className="ci-container">
      <div className="ci-header">
        <h1>Content Intelligence <InfoPanel title="Content Intelligence" description={"Content Intelligence provides deep analytics on what people are saying about your brand across all monitored platforms. Use the period selector (24h, 48h, 7d) to adjust the analysis window.\nKeyword Rankings shows the most frequently mentioned keywords and hashtags, ranked by volume. This helps you identify what topics are driving conversation.\nThe Issue Breakdown chart categorizes posts by broad category (positive feedback, complaints, questions) and by specific issue type (billing, cleanliness, staff, noise, food, value, amenities, outages).\nKeyword Sentiment Analysis shows the sentiment distribution for each top keyword — so you can see which topics are associated with positive vs negative sentiment.\nKeyword Trends tracks how keyword mention volume changes over time, helping you spot emerging issues or fading concerns.\nThe Location Breakdown shows which geographic locations are mentioned most frequently in posts, extracted automatically using AWS Comprehend entity detection.\nThe Sentiment Heatmap and Volume Heatmap show posting patterns by day of week and hour of day — useful for identifying when your audience is most active and when negative sentiment peaks.\nData is sourced from the analysis pipeline which runs sentiment analysis (AWS Comprehend) and issue classification (Amazon Bedrock Claude) on every scraped post."} /></h1>
        <div className="ci-period-selector">
          {PERIOD_OPTIONS.map(opt => (
            <button
              key={opt.value}
              className={`period-btn ${hours === opt.value ? 'active' : ''}`}
              onClick={() => setHours(opt.value)}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {error && <div className="ci-error">{error}</div>}

      {loading ? (
        <ContentIntelligenceSkeleton />
      ) : data && (
        <div className="ci-grid">
          <KeywordRankings keywords={data.keywordRankings} />
          <IssueBreakdownChart categoryBreakdown={data.categoryBreakdown} issueBreakdown={data.issueBreakdown} />
          {data.keywordTrends && data.keywordTrends.length > 0 && (
            <KeywordTrendChart series={data.keywordTrends} />
          )}
          <KeywordSentimentBar keywords={data.keywordRankings} />
          {data.locationBreakdown && (
            <div style={{ gridColumn: '1 / -1' }}>
              <LocationBreakdown locations={data.locationBreakdown} />
            </div>
          )}
          <SentimentHeatmap data={data.volumeHeatmap} label={PERIOD_OPTIONS.find(o => o.value === hours)?.label ?? 'Last 7 Days'} />
          <VolumeHeatmap data={data.volumeHeatmap} label={PERIOD_OPTIONS.find(o => o.value === hours)?.label ?? 'Last 7 Days'} />
        </div>
      )}
    </div>
  );
}
