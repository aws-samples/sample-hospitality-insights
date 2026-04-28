import { useState } from 'react';
import {
  AreaChart, Area, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts';
import type { IssueBreakdownPoint } from '../../types';
import './ContentIntelligence.css';

interface IssueBreakdownChartProps {
  categoryBreakdown: IssueBreakdownPoint[];
  issueBreakdown: IssueBreakdownPoint[];
}

const ISSUE_SERIES: { key: keyof Omit<IssueBreakdownPoint, 'timestamp'>; label: string; color: string }[] = [
  { key: 'outage',      label: 'Outage',      color: '#ef4444' },
  { key: 'staff',       label: 'Staff',       color: '#f97316' },
  { key: 'cleanliness', label: 'Cleanliness', color: '#eab308' },
  { key: 'billing',     label: 'Billing',     color: '#8b5cf6' },
  { key: 'noise',       label: 'Noise',       color: '#06b6d4' },
  { key: 'amenities',   label: 'Amenities',   color: '#3b82f6' },
  { key: 'food',        label: 'Food',        color: '#10b981' },
  { key: 'value',       label: 'Value',       color: '#f43f5e' },
  { key: 'other',       label: 'Other',       color: '#a3a3a3' },
];

export function IssueBreakdownChart({ categoryBreakdown, issueBreakdown }: IssueBreakdownChartProps) {
  const [negativeOnly, setNegativeOnly] = useState(false);

  const dataPoints = negativeOnly ? issueBreakdown : categoryBreakdown;
  const title = negativeOnly ? 'Issue Type Breakdown Over Time' : 'Category Breakdown Over Time';

  if (dataPoints.length === 0) {
    return (
      <div className="ci-card">
        <h2>{title}</h2>
        <p className="no-data">No data available for this period.</p>
      </div>
    );
  }

  const chartData = dataPoints.map(p => ({
    time: new Date(p.timestamp).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' }),
    ...Object.fromEntries(ISSUE_SERIES.map(s => [s.label, p[s.key]])),
  }));

  return (
    <div className="ci-card">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 8 }}>
        <h2 style={{ margin: 0 }}>{title}</h2>
        <label style={{ fontSize: 13, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
          <input type="checkbox" checked={negativeOnly} onChange={e => setNegativeOnly(e.target.checked)} />
          Negative only
        </label>
      </div>
      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="time" tick={{ fontSize: 11 }} interval="preserveStartEnd" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          {ISSUE_SERIES.map(s => (
            <Area key={s.key} type="monotone" dataKey={s.label} stackId="1"
              stroke={s.color} fill={s.color} fillOpacity={0.6} />
          ))}
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
