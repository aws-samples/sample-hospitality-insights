import {
  ComposedChart,
  Bar,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';
import type { HistoricalDataPoint } from '../../types';
import './Historical.css';

interface VolumeOverlayChartProps {
  dataPoints: HistoricalDataPoint[];
}

const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null;
  const volume = payload.find((p: any) => p.dataKey === 'volume');
  const negPct = payload.find((p: any) => p.dataKey === 'negativePct');
  return (
    <div className="chart-tooltip">
      <p className="tooltip-label">{label}</p>
      {volume && (
        <p className="tooltip-entry" style={{ color: volume.color }}>
          Volume: {volume.value} posts
        </p>
      )}
      {negPct && (
        <p className="tooltip-entry" style={{ color: negPct.color }}>
          Negative: {negPct.value.toFixed(1)}%
        </p>
      )}
    </div>
  );
};

export function VolumeOverlayChart({ dataPoints }: VolumeOverlayChartProps) {
  // Aggregate across platforms: sum volume, average negative %
  const byTimestamp = dataPoints.reduce((acc, point) => {
    const existing = acc.find(d => d.timestamp === point.timestamp);
    if (existing) {
      existing.totalVolume += point.count || 0;
      existing.negativeSum += point.sentimentDistribution.negative;
      existing.platformCount += 1;
    } else {
      acc.push({
        timestamp: point.timestamp,
        totalVolume: point.count || 0,
        negativeSum: point.sentimentDistribution.negative,
        platformCount: 1,
      });
    }
    return acc;
  }, [] as Array<{ timestamp: number; totalVolume: number; negativeSum: number; platformCount: number }>);

  const chartData = byTimestamp
    .sort((a, b) => a.timestamp - b.timestamp)
    .map(d => ({
      time: new Date(d.timestamp).toLocaleDateString(),
      volume: d.totalVolume,
      negativePct: d.negativeSum / d.platformCount,
    }));

  return (
    <div className="trend-chart">
      <h2>Post Volume vs. Negative Sentiment</h2>
      <ResponsiveContainer width="100%" height={400}>
        <ComposedChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="time" />
          <YAxis yAxisId="left" orientation="left" label={{ value: 'Posts', angle: -90, position: 'insideLeft', offset: 10 }} />
          <YAxis yAxisId="right" orientation="right" domain={[0, 100]} label={{ value: 'Negative %', angle: 90, position: 'insideRight', offset: 10 }} />
          <Tooltip content={<CustomTooltip />} />
          <Legend />
          <Bar yAxisId="left" dataKey="volume" fill="#94a3b8" name="Post Volume" opacity={0.7} />
          <Line yAxisId="right" type="monotone" dataKey="negativePct" stroke="#f87171" strokeWidth={2} dot={false} name="Negative %" />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
