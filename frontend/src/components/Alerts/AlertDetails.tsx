import type { Alert } from '../../types';
import './Alerts.css';

interface AlertDetailsProps {
  alert: Alert;
  onClose: () => void;
  onResolve: (alertId: string) => void;
  onAcknowledge: (alertId: string) => void;
  onDelete: (alertId: string) => void;
  isUpdating: boolean;
}

export function AlertDetails({ alert, onClose, onResolve, onAcknowledge, onDelete, isUpdating }: AlertDetailsProps) {
  // Normalize sentimentMetrics — API returns either current/baseline or before/after shapes
  const metrics = alert.sentimentMetrics as any;
  const current = metrics.current ?? metrics.after ?? null;
  const baseline = metrics.baseline ?? metrics.before ?? null;
  const getSeverityClass = (severity: string) => {
    return `alert-severity alert-${severity}`;
  };

  const formatTimestamp = (timestamp: number) => {
    const date = new Date(timestamp);
    return date.toLocaleString();
  };

  const getStatusBadge = (status: string) => {
    const statusClasses = {
      new: 'status-new',
      acknowledged: 'status-acknowledged',
      resolved: 'status-resolved'
    };
    return statusClasses[status as keyof typeof statusClasses] || 'status-new';
  };

  const calculateChange = (current: number, baseline: number) => {
    if (baseline === 0) return current > 0 ? '+100%' : '0%';
    const change = ((current - baseline) / baseline) * 100;
    return change > 0 ? `+${change.toFixed(1)}%` : `${change.toFixed(1)}%`;
  };

  return (
    <div className="alert-details-container">
      <div className="alert-details-header">
        <button onClick={onClose} className="back-button">
          ← Back to Alerts
        </button>
        <div className="header-actions">
          <h1>Alert Details</h1>
          <div className="action-buttons">
            {alert.status !== 'resolved' && (
              <>
                {alert.status === 'new' && (
                  <button 
                    onClick={() => onAcknowledge(alert.alertId)} 
                    className="acknowledge-button"
                    disabled={isUpdating}
                  >
                    {isUpdating ? 'Updating...' : 'Acknowledge'}
                  </button>
                )}
                <button 
                  onClick={() => onResolve(alert.alertId)} 
                  className="resolve-button"
                  disabled={isUpdating}
                >
                  {isUpdating ? 'Updating...' : 'Resolve'}
                </button>
              </>
            )}
            <button 
              onClick={() => onDelete(alert.alertId)} 
              className="delete-button"
              disabled={isUpdating}
            >
              {isUpdating ? 'Deleting...' : 'Delete'}
            </button>
          </div>
        </div>
      </div>

      <div className="alert-details-content">
        <div className="alert-details-card">
          <div className="alert-details-top">
            <div className="alert-details-badges">
              <span className={getSeverityClass(alert.severity)}>
                {alert.severity.toUpperCase()}
              </span>
              <span className={`status-badge ${getStatusBadge(alert.status)}`}>
                {alert.status}
              </span>
            </div>
            <div className="alert-details-meta">
              <div className="meta-item">
                <span className="meta-label">Alert ID:</span>
                <span className="meta-value">{alert.alertId}</span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Timestamp:</span>
                <span className="meta-value">{formatTimestamp(alert.timestamp)}</span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Platform:</span>
                <span className="meta-value">{alert.platform}</span>
              </div>
              <div className="meta-item">
                <span className="meta-label">Issue Type:</span>
                <span className="meta-value">{alert.issueType}</span>
              </div>
            </div>
          </div>

          <div className="alert-details-section">
            <h2>Sentiment Metrics</h2>
            <div className="metrics-comparison">
              {current && (
                <div className="metrics-column">
                  <h3>Current Period</h3>
                  <div className="metrics-grid">
                    <div className="metric-item">
                      <span className="metric-label">Total Posts:</span>
                      <span className="metric-value">{current.total ?? (current.positive + current.negative + current.neutral)}</span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">Negative:</span>
                      <span className="metric-value negative">
                        {current.negative}{current.negative_percentage != null ? ` (${current.negative_percentage}%)` : ''}
                      </span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">Neutral:</span>
                      <span className="metric-value neutral">{current.neutral}</span>
                    </div>
                    <div className="metric-item">
                      <span className="metric-label">Positive:</span>
                      <span className="metric-value positive">{current.positive}</span>
                    </div>
                  </div>
                </div>
              )}

              {baseline && (
                <>
                  <div className="metrics-column">
                    <h3>Baseline Period</h3>
                    <div className="metrics-grid">
                      <div className="metric-item">
                        <span className="metric-label">Total Posts:</span>
                        <span className="metric-value">{baseline.total ?? (baseline.positive + baseline.negative + baseline.neutral)}</span>
                      </div>
                      <div className="metric-item">
                        <span className="metric-label">Negative:</span>
                        <span className="metric-value negative">
                          {baseline.negative}{baseline.negative_percentage != null ? ` (${baseline.negative_percentage}%)` : ''}
                        </span>
                      </div>
                      <div className="metric-item">
                        <span className="metric-label">Neutral:</span>
                        <span className="metric-value neutral">{baseline.neutral}</span>
                      </div>
                      <div className="metric-item">
                        <span className="metric-label">Positive:</span>
                        <span className="metric-value positive">{baseline.positive}</span>
                      </div>
                    </div>
                  </div>

                  {current && (
                    <div className="metrics-column">
                      <h3>Change</h3>
                      <div className="metrics-grid">
                        <div className="metric-item">
                          <span className="metric-label">Total Posts:</span>
                          <span className="metric-value">
                            {calculateChange(current.total ?? (current.positive + current.negative + current.neutral), baseline.total ?? (baseline.positive + baseline.negative + baseline.neutral))}
                          </span>
                        </div>
                        <div className="metric-item">
                          <span className="metric-label">Negative:</span>
                          <span className="metric-value negative">{calculateChange(current.negative, baseline.negative)}</span>
                        </div>
                        <div className="metric-item">
                          <span className="metric-label">Neutral:</span>
                          <span className="metric-value">{calculateChange(current.neutral, baseline.neutral)}</span>
                        </div>
                        <div className="metric-item">
                          <span className="metric-label">Positive:</span>
                          <span className="metric-value">{calculateChange(current.positive, baseline.positive)}</span>
                        </div>
                      </div>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>

          {(alert as any).triggeringPosts && (alert as any).triggeringPosts.length > 0 && (
            <div className="alert-details-section">
              <h2>Triggering Posts ({(alert as any).triggeringPosts.length})</h2>
              <div className="sample-posts-list">
                {(alert as any).triggeringPosts.map((post: any, index: number) => (
                  <div key={post.postId || index} className="sample-post">
                    <div className="post-header">
                      <span className="post-author">{post.author}</span>
                      <span className="post-timestamp">{formatTimestamp(post.timestamp)}</span>
                    </div>
                    <div className="post-content">{post.content}</div>
                    <div className="post-footer">
                      {post.url && (
                        <a href={post.url} target="_blank" rel="noopener noreferrer">
                          View on Reddit →
                        </a>
                      )}
                      {post.commentId && (
                        <span className="post-id-info">Comment ID: {post.commentId}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {alert.samplePosts && alert.samplePosts.length > 0 && (
            <div className="alert-details-section">
              <h2>Sample Posts</h2>
              <div className="sample-posts-list">
                {alert.samplePosts.map((post, index) => (
                  <div key={post.postId || index} className="sample-post">
                    <div className="post-header">
                      <span className="post-author">{post.author}</span>
                      <span className="post-timestamp">{formatTimestamp(post.timestamp)}</span>
                    </div>
                    <div className="post-content">{post.content}</div>
                    {post.url && (
                      <div className="post-footer">
                        <a href={post.url} target="_blank" rel="noopener noreferrer">
                          View Original Post →
                        </a>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {alert.notes && alert.notes.length > 0 && (
            <div className="alert-details-section">
              <h2>Notes</h2>
              <div className="notes-list">
                {alert.notes.map((note, index) => (
                  <div key={index} className="note-item">
                    {note}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
