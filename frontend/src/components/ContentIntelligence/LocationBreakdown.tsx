import { useState } from 'react';
import { BarChart, Bar, XAxis, YAxis, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { LocationBreakdownItem } from '../../types';

interface Props {
  locations: LocationBreakdownItem[];
}

export function LocationBreakdown({ locations }: Props) {
  const [negativeOnly, setNegativeOnly] = useState(false);

  if (!locations || locations.length === 0) {
    return (
      <div className="ci-card">
        <h3>Sentiment by Location</h3>
        <p className="ci-empty">No location data available yet. Location extraction runs on new posts.</p>
      </div>
    );
  }

  // Top 20 by total (or by negative if filter active), then apply filter
  const sorted = negativeOnly
    ? [...locations].sort((a, b) => b.negative - a.negative).filter(l => l.negative > 0).slice(0, 20)
    : [...locations].sort((a, b) => b.total - a.total).slice(0, 20);

  const data = sorted.map(l => ({
    location: l.location,
    Negative: l.negative,
    ...(negativeOnly ? {} : { Neutral: l.neutral, Positive: l.positive }),
  }));

  const chartHeight = Math.max(200, data.length * 36);

  return (
    <div className="ci-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
        <h3 style={{ margin: 0 }}>Sentiment by Location</h3>
        <label style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
          <input
            type="checkbox"
            checked={negativeOnly}
            onChange={e => setNegativeOnly(e.target.checked)}
          />
          Negative only
        </label>
      </div>
      <ResponsiveContainer width="100%" height={chartHeight}>
        <BarChart data={data} layout="vertical" margin={{ left: 16, right: 16, top: 8, bottom: 8 }}>
          <XAxis type="number" allowDecimals={false} tick={{ fontSize: 11 }} />
          <YAxis type="category" dataKey="location" width={110} tick={{ fontSize: 11 }} />
          <Tooltip />
          <Legend />
          <Bar dataKey="Negative" stackId="a" fill="#ef4444" />
          {!negativeOnly && <Bar dataKey="Neutral" stackId="a" fill="#94a3b8" />}
          {!negativeOnly && <Bar dataKey="Positive" stackId="a" fill="#22c55e" />}
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
