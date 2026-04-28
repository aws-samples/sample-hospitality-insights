import { useState } from 'react';
import { PieChart, Pie, Cell, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { IssueBreakdownPoint } from '../../types';
import './ContentIntelligence.css';

interface IssueTypePieChartProps {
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
  { key: 'none',        label: 'None',        color: '#e2e8f0' },
];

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

export function IssueTypePieChart({ categoryBreakdown, issueBreakdown }: IssueTypePieChartProps) {
  const [negativeOnly, setNegativeOnly] = useState(false);

  const dataPoints = negativeOnly ? issueBreakdown : categoryBreakdown;
  const title = negativeOnly ? 'Issue Type Distribution' : 'Category Distribution';

  const totals = ISSUE_SERIES.map(s => ({
    name: s.label,
    value: dataPoints.reduce((sum, p) => sum + (p[s.key] as number), 0),
    color: s.color,
  })).filter(d => d.value > 0);

  if (totals.length === 0) {
    return (
      <div className="ci-card">
        <h2>{title}</h2>
        <p className="no-data">No data available for this period.</p>
      </div>
    );
  }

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
        <PieChart>
          <Pie data={totals} cx="50%" cy="50%" outerRadius={110} dataKey="value" labelLine={false} label={renderLabel}>
            {totals.map(entry => (
              <Cell key={entry.name} fill={entry.color} />
            ))}
          </Pie>
          <Tooltip formatter={(value: number) => [value, 'Posts']} />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </div>
  );
}
