import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import type { HistoricalDataPoint } from '../../types';
import './Historical.css';

interface TrendChartProps {
  dataPoints: HistoricalDataPoint[];
}

// Custom tooltip component
const CustomTooltip = ({ active, payload, label }: any) => {
  if (active && payload && payload.length) {
    const data = payload[0].payload;
    const totalPosts = data.positiveCount + data.negativeCount + data.neutralCount;
    
    return (
      <div className="chart-tooltip">
        <p className="tooltip-label">{label}</p>
        <p className="tooltip-total">
          Total: {totalPosts} {totalPosts === 1 ? 'item' : 'items'}
        </p>
        {payload.map((entry: any) => (
          <p key={entry.name} className="tooltip-entry" style={{ color: entry.color }}>
            {entry.name}: {entry.value.toFixed(2)}% ({data[`${entry.dataKey}Count`]} {data[`${entry.dataKey}Count`] === 1 ? 'item' : 'items'})
          </p>
        ))}
      </div>
    );
  }
  return null;
};

export function TrendChart({ dataPoints }: TrendChartProps) {
  // Group data by timestamp and aggregate sentiment across platforms
  const aggregatedData = dataPoints.reduce((acc, point) => {
    const existing = acc.find(d => d.timestamp === point.timestamp);
    if (existing) {
      existing.positive += point.sentimentDistribution.positive;
      existing.negative += point.sentimentDistribution.negative;
      existing.neutral += point.sentimentDistribution.neutral;
      existing.count += point.count || 0;
      existing.platformCount += 1;
    } else {
      acc.push({
        timestamp: point.timestamp,
        positive: point.sentimentDistribution.positive,
        negative: point.sentimentDistribution.negative,
        neutral: point.sentimentDistribution.neutral,
        count: point.count || 0,
        platformCount: 1,
      });
    }
    return acc;
  }, [] as Array<{ timestamp: number; positive: number; negative: number; neutral: number; count: number; platformCount: number }>);

  // Sort by timestamp and format for display
  const chartData = aggregatedData
    .sort((a, b) => a.timestamp - b.timestamp)
    .map(d => {
      // Average percentages across platforms
      const positive = d.positive / d.platformCount;
      const negative = d.negative / d.platformCount;
      const neutral = d.neutral / d.platformCount;

      // Calculate individual counts based on percentages
      const positiveCount = Math.round((positive / 100) * d.count);
      const negativeCount = Math.round((negative / 100) * d.count);
      const neutralCount = Math.round((neutral / 100) * d.count);
      
      return {
        time: new Date(d.timestamp).toLocaleDateString(),
        positive,
        negative,
        neutral,
        positiveCount,
        negativeCount,
        neutralCount,
      };
    });

  return (
    <div className="trend-chart">
      <h2>Sentiment Trends Over Time</h2>
      <ResponsiveContainer width="100%" height={400}>
        <LineChart data={chartData}>
          <CartesianGrid strokeDasharray="3 3" />
          <XAxis dataKey="time" />
          <YAxis />
          <Tooltip content={<CustomTooltip />} />
          <Legend />
          <Line type="monotone" dataKey="positive" stroke="#4ade80" strokeWidth={2} name="Positive" />
          <Line type="monotone" dataKey="neutral" stroke="#94a3b8" strokeWidth={2} name="Neutral" />
          <Line type="monotone" dataKey="negative" stroke="#f87171" strokeWidth={2} name="Negative" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
