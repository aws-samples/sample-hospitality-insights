import type { PlatformMetrics } from '../../types';
import './Dashboard.css';

interface PlatformHealthCardsProps {
  platforms: PlatformMetrics[];
}

const PLATFORM_COLORS: Record<string, string> = {
  reddit: '#ff4500',
  twitter: '#1da1f2',
  tripadvisor: '#00af87',
};

const PLATFORM_ICONS: Record<string, string> = {
  reddit: 'R',
  twitter: 'X',
  tripadvisor: 'TA',
};

export function PlatformHealthCards({ platforms }: PlatformHealthCardsProps) {
  if (platforms.length === 0) {
    return (
      <div className="dashboard-card">
        <h2>Platform Health</h2>
        <p className="no-data">No platform data available</p>
      </div>
    );
  }

  return (
    <div className="dashboard-card">
      <h2>Platform Health</h2>
      <div className="platform-cards-list">
        {platforms.map(p => {
          const total = p.sentimentDistribution.positive + p.sentimentDistribution.negative + p.sentimentDistribution.neutral;
          const negPct = total === 0 ? 0 : Math.round((p.sentimentDistribution.negative / total) * 100);
          const posPct = total === 0 ? 0 : Math.round((p.sentimentDistribution.positive / total) * 100);
          const color = PLATFORM_COLORS[p.platform] ?? '#667eea';
          const icon = PLATFORM_ICONS[p.platform] ?? p.platform[0].toUpperCase();

          const healthColor = negPct >= 50 ? '#f87171' : negPct >= 30 ? '#facc15' : '#4ade80';
          const healthLabel = negPct >= 50 ? 'At Risk' : negPct >= 30 ? 'Watch' : 'Healthy';

          return (
            <div key={p.platform} className="platform-health-card">
              <div className="phc-left">
                <div className="phc-icon" style={{ background: color }}>{icon}</div>
                <div className="phc-name">{p.platform}</div>
              </div>
              <div className="phc-bar-section">
                <div className="phc-bar-track">
                  <div className="phc-bar-fill phc-bar-pos" style={{ width: `${posPct}%` }} />
                  <div className="phc-bar-fill phc-bar-neg" style={{ width: `${negPct}%` }} />
                </div>
                <div className="phc-bar-labels">
                  <span style={{ color: '#4ade80' }}>{posPct}% pos</span>
                  <span style={{ color: '#f87171' }}>{negPct}% neg</span>
                </div>
              </div>
              <div className="phc-right">
                <span className="phc-status" style={{ color: healthColor }}>{healthLabel}</span>
                <span className="phc-count">{total.toLocaleString()} posts</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
