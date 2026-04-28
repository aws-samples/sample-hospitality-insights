import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { PlatformMetrics } from '../../types';
import './Dashboard.css';

interface SentimentDistributionProps {
  platforms: PlatformMetrics[];
}

export function SentimentDistribution({ platforms }: SentimentDistributionProps) {
  const data = platforms.map(p => ({
    platform: p.platform,
    positive: p.sentimentDistribution.positive,
    negative: p.sentimentDistribution.negative,
    neutral: p.sentimentDistribution.neutral,
  }));

  return (
    <div className="dashboard-card">
      <h2>Sentiment Distribution by Platform</h2>
      <ResponsiveContainer width="100%" height={300}>
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="platform" />
          <YAxis />
          <Tooltip />
          <Legend />
          <Bar dataKey="positive" fill="#4ade80" name="Positive" />
          <Bar dataKey="neutral" fill="#94a3b8" name="Neutral" />
          <Bar dataKey="negative" fill="#f87171" name="Negative" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
