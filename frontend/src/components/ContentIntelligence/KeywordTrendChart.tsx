import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import type { KeywordTrendSeries } from '../../types';

interface KeywordTrendChartProps {
  series: KeywordTrendSeries[];
}

const COLORS = ['#f87171', '#fb923c', '#facc15', '#a78bfa', '#60a5fa'];

export function KeywordTrendChart({ series }: KeywordTrendChartProps) {
  if (!series || series.length === 0) return null;

  // Merge all timestamps into a unified timeline
  const allTimestamps = Array.from(
    new Set(series.flatMap(s => s.dataPoints.map(d => d.timestamp)))
  ).sort((a, b) => a - b);

  const chartData = allTimestamps.map(ts => {
    const row: Record<string, any> = {
      time: new Date(ts).toLocaleDateString(),
    };
    series.forEach(s => {
      const point = s.dataPoints.find(d => d.timestamp === ts);
      row[s.keyword] = point?.count ?? 0;
    });
    return row;
  });

  return (
    <div className="ci-chart-card">
      <h2>Negative Keyword Trends Over Time</h2>
      <ResponsiveContainer width="100%" height={350}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="time" />
          <YAxis allowDecimals={false} />
          <Tooltip />
          <Legend />
          {series.map((s, i) => (
            <Line
              key={s.keyword}
              type="monotone"
              dataKey={s.keyword}
              stroke={COLORS[i % COLORS.length]}
              strokeWidth={2}
              dot={false}
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
