import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import type { KeywordRanking } from '../../types';
import './ContentIntelligence.css';

interface KeywordSentimentBarProps {
  keywords: KeywordRanking[];
  topN?: number;
}

export function KeywordSentimentBar({ keywords, topN = 10 }: KeywordSentimentBarProps) {
  const chartData = keywords
    .slice(0, topN)
    .map(k => ({
      keyword: k.keyword,
      Negative: k.negative,
      Neutral: k.neutral,
      Positive: k.positive,
    }));

  if (chartData.length === 0) {
    return (
      <div className="ci-card">
        <h2>Keyword Sentiment Breakdown</h2>
        <p className="no-data">No keyword data available for this period.</p>
      </div>
    );
  }

  return (
    <div className="ci-card">
      <h2>Keyword Sentiment Breakdown</h2>
      <ResponsiveContainer width="100%" height={320}>
        <BarChart data={chartData} layout="vertical" margin={{ left: 10, right: 20 }}>
          <CartesianGrid strokeDasharray="3 3" horizontal={false} />
          <XAxis type="number" allowDecimals={false} />
          <YAxis type="category" dataKey="keyword" width={100} tick={{ fontSize: 12 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey="Negative" stackId="a" fill="#f87171" />
          <Bar dataKey="Neutral" stackId="a" fill="#94a3b8" />
          <Bar dataKey="Positive" stackId="a" fill="#4ade80" />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
