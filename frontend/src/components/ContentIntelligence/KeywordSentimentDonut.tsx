import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { KeywordRanking } from '../../types';
import './ContentIntelligence.css';

interface KeywordSentimentDonutProps {
  keywords: KeywordRanking[];
}

const COLORS = {
  Negative: '#f87171',
  Neutral: '#94a3b8',
  Positive: '#4ade80',
};

const RADIAN = Math.PI / 180;
const renderLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, percent }: any) => {
  if (percent < 0.05) return null;
  const radius = innerRadius + (outerRadius - innerRadius) * 0.5;
  const x = cx + radius * Math.cos(-midAngle * RADIAN);
  const y = cy + radius * Math.sin(-midAngle * RADIAN);
  return (
    <text x={x} y={y} fill="white" textAnchor="middle" dominantBaseline="central" fontSize={13} fontWeight={600}>
      {`${(percent * 100).toFixed(0)}%`}
    </text>
  );
};

export function KeywordSentimentDonut({ keywords }: KeywordSentimentDonutProps) {
  const totals = keywords.reduce(
    (acc, k) => {
      acc.Negative += k.negative;
      acc.Neutral += k.neutral;
      acc.Positive += k.positive;
      return acc;
    },
    { Negative: 0, Neutral: 0, Positive: 0 }
  );

  const pieData = Object.entries(totals)
    .filter(([, v]) => v > 0)
    .map(([name, value]) => ({ name, value }));

  const total = pieData.reduce((s, d) => s + d.value, 0);

  if (pieData.length === 0) {
    return (
      <div className="ci-card">
        <h2>Keyword Sentiment Split</h2>
        <p className="no-data">No keyword data available for this period.</p>
      </div>
    );
  }

  return (
    <div className="ci-card">
      <h2>Keyword Sentiment Split</h2>
      <ResponsiveContainer width="100%" height={300}>
        <PieChart>
          <Pie
            data={pieData}
            cx="50%"
            cy="50%"
            innerRadius={70}
            outerRadius={110}
            dataKey="value"
            labelLine={false}
            label={renderLabel}
          >
            {pieData.map(entry => (
              <Cell key={entry.name} fill={COLORS[entry.name as keyof typeof COLORS]} />
            ))}
          </Pie>
          <Tooltip formatter={(value: number) => [`${value} (${((value / total) * 100).toFixed(1)}%)`, 'Posts']} />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
