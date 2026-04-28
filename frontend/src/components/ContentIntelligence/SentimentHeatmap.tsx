import type { VolumeHeatmapCell } from '../../types';
import './SentimentHeatmap.css';

interface Props {
  data: VolumeHeatmapCell[];
  label?: string;
}

const HOURS = Array.from({ length: 24 }, (_, i) => i);
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

function getSentimentColor(cell: VolumeHeatmapCell): string {
  if (cell.count === 0) return '#f1f5f9';
  const negRatio = cell.negative / cell.count;
  const posRatio = cell.positive / cell.count;
  // Red for high negative, green for high positive, yellow for mixed/neutral
  if (negRatio >= 0.6) return negRatio >= 0.8 ? '#dc2626' : '#ef4444';
  if (posRatio >= 0.6) return posRatio >= 0.8 ? '#16a34a' : '#22c55e';
  if (negRatio >= 0.3) return '#f97316'; // orange — leaning negative
  return '#facc15'; // yellow — mostly neutral/mixed
}

function getTooltip(cell: VolumeHeatmapCell): string {
  if (cell.count === 0) return `${cell.day} ${cell.hour}:00 — no posts`;
  const negPct = Math.round((cell.negative / cell.count) * 100);
  const posPct = Math.round((cell.positive / cell.count) * 100);
  const neuPct = 100 - negPct - posPct;
  return `${cell.day} ${cell.hour}:00 — ${cell.count} post${cell.count !== 1 ? 's' : ''}\n${negPct}% negative · ${posPct}% positive · ${neuPct}% neutral`;
}

export function SentimentHeatmap({ data, label = 'Last 7 Days' }: Props) {
  const getCell = (day: string, hour: number) =>
    data.find(d => d.day === day && d.hour === hour);

  return (
    <div className="dashboard-card heatmap-card sentiment-heatmap-card">
      <h2>Sentiment by Hour &amp; Day ({label})</h2>
      <div className="heatmap-container">
        <div className="heatmap-grid">
          <div className="heatmap-corner" />
          {HOURS.map(h => (
            <div key={h} className="heatmap-hour-label">
              {h % 6 === 0 ? `${h}:00` : ''}
            </div>
          ))}
          {DAYS.map(day => (
            <>
              <div key={`label-${day}`} className="heatmap-day-label">{day}</div>
              {HOURS.map(hour => {
                const cell = getCell(day, hour) ?? { day, dayIndex: 0, hour, count: 0, negative: 0, positive: 0, neutral: 0 };
                return (
                  <div
                    key={`${day}-${hour}`}
                    className="heatmap-cell"
                    style={{ backgroundColor: getSentimentColor(cell) }}
                    title={getTooltip(cell)}
                  />
                );
              })}
            </>
          ))}
        </div>

        <div className="heatmap-legend sentiment-heatmap-legend">
          <div className="sh-legend-item"><span className="sh-swatch" style={{ background: '#16a34a' }} />Positive</div>
          <div className="sh-legend-item"><span className="sh-swatch" style={{ background: '#facc15' }} />Neutral</div>
          <div className="sh-legend-item"><span className="sh-swatch" style={{ background: '#f97316' }} />Mixed</div>
          <div className="sh-legend-item"><span className="sh-swatch" style={{ background: '#ef4444' }} />Negative</div>
          <div className="sh-legend-item"><span className="sh-swatch" style={{ background: '#f1f5f9', border: '1px solid #e2e8f0' }} />No data</div>
        </div>
      </div>
    </div>
  );
}
