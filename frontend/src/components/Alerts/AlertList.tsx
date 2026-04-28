import { useState } from 'react';
import type { Alert } from '../../types';
import './Alerts.css';

interface AlertListProps {
  alerts: Alert[];
  selectedAlert: Alert | null;
  onAlertSelect: (alert: Alert | null) => void;
  statusFilter: string;
  onStatusFilterChange: (status: string) => void;
}

export function AlertList({ alerts, selectedAlert, onAlertSelect, statusFilter, onStatusFilterChange }: AlertListProps) {
  // Filters
  const [platformFilter, setPlatformFilter] = useState<string>('all');
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [issueTypeFilter, setIssueTypeFilter] = useState<string>('all');
  const [searchQuery, setSearchQuery] = useState<string>('');

  const handleAlertClick = (alert: Alert) => {
    onAlertSelect(alert);
  };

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

  // Apply filters
  const filteredAlerts = alerts.filter(alert => {
    // Platform filter
    if (platformFilter !== 'all' && alert.platform !== platformFilter) {
      return false;
    }
    
    // Severity filter
    if (severityFilter !== 'all' && alert.severity !== severityFilter) {
      return false;
    }
    
    // Issue type filter
    if (issueTypeFilter !== 'all' && alert.issueType !== issueTypeFilter) {
      return false;
    }
    
    // Note: Status filter is handled by the parent component via API call
    // No need to filter by status here since we only fetch the selected status
    
    // Search query
    if (searchQuery) {
      const query = searchQuery.toLowerCase();
      return (
        alert.platform.toLowerCase().includes(query) ||
        alert.issueType.toLowerCase().includes(query) ||
        alert.alertId.toLowerCase().includes(query)
      );
    }
    
    return true;
  });

  return (
    <div className="alerts-list-container">
      <div className="alerts-filters">
        <div className="filter-group">
          <label>Platform:</label>
          <select value={platformFilter} onChange={(e) => setPlatformFilter(e.target.value)}>
            <option value="all">All Platforms</option>
            <option value="twitter">Twitter</option>
            <option value="reddit">Reddit</option>
            <option value="tripadvisor">TripAdvisor</option>
          </select>
        </div>

        <div className="filter-group">
          <label>Severity:</label>
          <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}>
            <option value="all">All Severities</option>
            <option value="high">High</option>
            <option value="medium">Medium</option>
            <option value="low">Low</option>
          </select>
        </div>

        <div className="filter-group">
          <label>Issue Type:</label>
          <select value={issueTypeFilter} onChange={(e) => setIssueTypeFilter(e.target.value)}>
            <option value="all">All Types</option>
            <option value="outage">Outage</option>
            <option value="brand">Brand</option>
            <option value="news">News</option>
          </select>
        </div>

        <div className="filter-group">
          <label>Status:</label>
          <select value={statusFilter} onChange={(e) => onStatusFilterChange(e.target.value)}>
            <option value="all">All Statuses</option>
            <option value="new">New</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>

        <div className="filter-group search-group">
          <label>Search:</label>
          <input
            type="text"
            placeholder="Search alerts..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      <div className="alerts-list">
        {filteredAlerts.length === 0 ? (
          <div className="no-alerts">No alerts found</div>
        ) : (
          <div className="alerts-grid">
            {filteredAlerts.map((alert) => (
              <div
                key={alert.alertId}
                className={`alert-card ${selectedAlert?.alertId === alert.alertId ? 'selected' : ''} ${alert.status === 'new' && alert.severity === 'high' ? 'pulse-high' : ''} ${alert.status === 'new' && alert.severity === 'medium' ? 'pulse-medium' : ''}`}
                onClick={() => handleAlertClick(alert)}
              >
                <div className="alert-card-header">
                  <span className={getSeverityClass(alert.severity)}>
                    {alert.severity.toUpperCase()}
                  </span>
                  <span className={`status-badge ${getStatusBadge(alert.status)}`}>
                    {alert.status}
                  </span>
                </div>

                <div className="alert-card-body">
                  <div className="alert-platform-type">
                    <strong>{alert.platform}</strong> - {alert.issueType}
                  </div>
                  <div className="alert-timestamp">
                    {formatTimestamp(alert.timestamp)}
                  </div>
                  <div className="alert-metrics-summary">
                    <div className="metric">
                      <span className="metric-label">Negative:</span>
                      <span className="metric-value negative">
                        {alert.sentimentMetrics.current.negative_percentage}%
                      </span>
                    </div>
                    <div className="metric">
                      <span className="metric-label">Total Posts:</span>
                      <span className="metric-value">
                        {alert.sentimentMetrics.current.total}
                      </span>
                    </div>
                  </div>
                </div>

                <div className="alert-card-footer">
                  <span className="view-details">View Details →</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
