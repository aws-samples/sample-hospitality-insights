import { PieChart, Pie, Cell, ResponsiveContainer } from 'recharts';
import type { PlatformMetrics } from '../../types';
import './Dashboard.css';

interface SentimentGaugeProps {
  platforms: PlatformMetrics[];
}

export function SentimentGauge({ platforms }: SentimentGaugeProps) {
  const totals = platforms.reduce(
    (acc, p) => {
      acc.positive += p.sentimentDistribution.positive;
      acc.negative += p.sentimentDistribution.negative;
      acc.neutral += p.sentimentDistribution.neutral;
      return acc;
    },
    { positive: 0, negative: 0, neutral: 0 }
  );

  const total = totals.positive + totals.negative + totals.neutral;

  // Health score: 0-100 where 100 = all positive, 0 = all negative
  // Formula: (positive - negative) / total, normalized to 0-100
  const score = total === 0 ? 50 : Math.round(((totals.positive - totals.negative) / total) * 50 + 50);

  const getScoreColor = (s: number) => {
    if (s >= 65) return '#4ade80';
    if (s >= 45) return '#facc15';
    return '#f87171';
  };

  const getScoreLabel = (s: number) => {
    if (s >= 65) return 'Healthy';
    if (s >= 45) return 'Neutral';
    return 'At Risk';
  };

  const color = getScoreColor(score);

  // Gauge is a half-donut (180 degrees), startAngle=180, endAngle=0
  const filled = (score / 100) * 180;
  const gaugeData = [
    { value: filled },
    { value: 180 - filled },
  ];

  const positivePct = total === 0 ? 0 : Math.round((totals.positive / total) * 100);
  const negativePct = total === 0 ? 0 : Math.round((totals.negative / total) * 100);
  const neutralPct = total === 0 ? 0 : Math.round((totals.neutral / total) * 100);

  return (
    <div className="dashboard-card sentiment-gauge-card">
      <h2>Sentiment Health Score</h2>
      <div className="gauge-wrapper">
        <ResponsiveContainer width="100%" height={200}>
          <PieChart>
            {/* Background track */}
            <Pie
              data={[{ value: 180 }, { value: 180 }]}
              cx="50%"
              cy="85%"
              startAngle={180}
              endAngle={0}
              innerRadius={80}
              outerRadius={110}
              dataKey="value"
              stroke="none"
              isAnimationActive={false}
            >
              <Cell fill="#e2e8f0" />
              <Cell fill="transparent" />
            </Pie>
            {/* Filled arc */}
            <Pie
              data={gaugeData}
              cx="50%"
              cy="85%"
              startAngle={180}
              endAngle={0}
              innerRadius={80}
              outerRadius={110}
              dataKey="value"
              stroke="none"
            >
              <Cell fill={color} />
              <Cell fill="transparent" />
            </Pie>
          </PieChart>
        </ResponsiveContainer>
        <div className="gauge-score" style={{ color }}>
          <span className="gauge-number">{score}</span>
          <span className="gauge-label">{getScoreLabel(score)}</span>
        </div>
      </div>
      <div className="gauge-breakdown">
        <div className="gauge-stat">
          <span className="gauge-stat-dot" style={{ background: '#4ade80' }} />
          <span>{positivePct}% Positive</span>
          <span className="gauge-stat-count">({totals.positive})</span>
        </div>
        <div className="gauge-stat">
          <span className="gauge-stat-dot" style={{ background: '#94a3b8' }} />
          <span>{neutralPct}% Neutral</span>
          <span className="gauge-stat-count">({totals.neutral})</span>
        </div>
        <div className="gauge-stat">
          <span className="gauge-stat-dot" style={{ background: '#f87171' }} />
          <span>{negativePct}% Negative</span>
          <span className="gauge-stat-count">({totals.negative})</span>
        </div>
      </div>
      <p className="gauge-total">{total.toLocaleString()} posts in last 24h</p>
    </div>
  );
}
