import { useNavigate } from 'react-router-dom';
import type { Alert } from '../../types';
import './Dashboard.css';

interface RecentAlertsProps {
  alerts: Alert[];
}

export function RecentAlerts({ alerts }: RecentAlertsProps) {
  const navigate = useNavigate();

  const getSeverityClass = (severity: string) => `alert-severity alert-${severity}`;

  const formatTimestamp = (timestamp: number) => {
    const date = new Date(timestamp);
    const now = new Date();
    const diffMins = Math.floor((now.getTime() - date.getTime()) / 60000);
    if (diffMins < 60) return `${diffMins}m ago`;
    if (diffMins < 1440) return `${Math.floor(diffMins / 60)}h ago`;
    return date.toLocaleDateString();
  };

  return (
    <div className="dashboard-card">
      <h2>Recent Alerts</h2>
      <div className="alerts-list">
        {alerts.length === 0 ? (
          <p className="no-data">No recent alerts</p>
        ) : (
          alerts.slice(0, 3).map((alert) => (
            <div
              key={alert.alertId}
              className={`alert-item clickable${alert.status === 'new' && alert.severity === 'high' ? ' pulse-high' : alert.status === 'new' && alert.severity === 'medium' ? ' pulse-medium' : ''}`}
              onClick={() => navigate('/alerts')}
            >
              <div className="alert-header">
                <span className={getSeverityClass(alert.severity)}>
                  {alert.severity.toUpperCase()}
                </span>
                <span className="alert-time">{formatTimestamp(alert.timestamp)}</span>
              </div>
              <div className="alert-content">
                <div className="alert-platform">{alert.platform}</div>
                <div className="alert-type">{alert.issueType} issue detected</div>
              </div>
              <div className="alert-metrics">
                {(alert.sentimentMetrics as any)?.current?.negative != null ? (
                  <span className="metric-change negative">
                    {(alert.sentimentMetrics as any).current.negative} negative posts
                  </span>
                ) : (
                  <span className="metric-change negative">Alert detected</span>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
