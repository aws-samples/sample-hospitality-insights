import type { VolumeHeatmapCell } from '../../types';
import './Dashboard.css';

interface VolumeHeatmapProps {
  data: VolumeHeatmapCell[];
  label?: string;
}

const HOURS = Array.from({ length: 24 }, (_, i) => i);
const DAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

export function VolumeHeatmap({ data, label = 'Last 7 Days' }: VolumeHeatmapProps) {
  const maxCount = Math.max(...data.map(d => d.count), 1);

  const getCell = (day: string, hour: number) =>
    data.find(d => d.day === day && d.hour === hour);

  const getColor = (count: number): string => {
    if (count === 0) return '#f1f5f9';
    const intensity = count / maxCount;
    if (intensity < 0.25) return '#bfdbfe';
    if (intensity < 0.5) return '#60a5fa';
    if (intensity < 0.75) return '#2563eb';
    return '#1e3a8a';
  };

  return (
    <div className="dashboard-card heatmap-card">
      <h2>Post Volume by Hour &amp; Day ({label})</h2>
      <div className="heatmap-container">
        <div className="heatmap-grid">
          {/* Hour labels */}
          <div className="heatmap-corner" />
          {HOURS.map(h => (
            <div key={h} className="heatmap-hour-label">
              {h % 6 === 0 ? `${h}:00` : ''}
            </div>
          ))}

          {/* Rows */}
          {DAYS.map(day => (
            <>
              <div key={`label-${day}`} className="heatmap-day-label">{day}</div>
              {HOURS.map(hour => {
                const cell = getCell(day, hour);
                const count = cell?.count ?? 0;
                return (
                  <div
                    key={`${day}-${hour}`}
                    className="heatmap-cell"
                    style={{ backgroundColor: getColor(count) }}
                    title={`${day} ${hour}:00 — ${count} post${count !== 1 ? 's' : ''}`}
                  />
                );
              })}
            </>
          ))}
        </div>

        <div className="heatmap-legend">
          <span className="legend-label">Low</span>
          {[0, 0.25, 0.5, 0.75, 1].map(v => (
            <div
              key={v}
              className="legend-swatch"
              style={{ backgroundColor: getColor(Math.round(v * maxCount)) }}
            />
          ))}
          <span className="legend-label">High</span>
        </div>
      </div>
    </div>
  );
}
