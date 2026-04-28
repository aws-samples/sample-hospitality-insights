import { useState, useEffect } from 'react';
import type { PlatformStatus } from '../../types';
import { fetchPlatformStatuses, enablePlatform, disablePlatform, updatePlatformSubreddit, fetchTableConfig } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import './Admin.css';

export function PlatformConfig() {
  const [platforms, setPlatforms] = useState<PlatformStatus[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [editingField, setEditingField] = useState<string | null>(null);
  const [fieldValue, setFieldValue] = useState('');
  const [demoMode, setDemoMode] = useState(false);

  useEffect(() => {
    loadPlatforms();
    fetchTableConfig().then(c => setDemoMode(c.demoMode)).catch(() => {});
  }, []);

  const requireAdmin = useAdminGuard(setError);

  const loadPlatforms = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchPlatformStatuses();
      setPlatforms(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load platform statuses');
    } finally {
      setLoading(false);
    }
  };

  const handleTogglePlatform = async (platform: PlatformStatus) => {
    if (!requireAdmin()) return;
    try {
      setError(null);
      setSuccess(null);

      if (platform.enabled) {
        await disablePlatform(platform.sourceId);
        setSuccess(`${platform.platform} disabled successfully`);
      } else {
        await enablePlatform(platform.sourceId);
        setSuccess(`${platform.platform} enabled successfully`);
      }

      await loadPlatforms();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle platform');
    }
  };

  const handleEditField = (platform: PlatformStatus, field: 'subreddit' | 'hashtag') => {
    if (!requireAdmin()) return;
    setEditingField(`${platform.sourceId}-${field}`);
    setFieldValue(field === 'subreddit' ? (platform.subreddit || '') : (platform.hashtag || ''));
  };

  const handleSaveField = async (sourceId: string, field: 'subreddit' | 'hashtag') => {
    if (!requireAdmin()) return;
    try {
      setError(null);
      setSuccess(null);

      if (!fieldValue.trim()) {
        setError(`${field === 'subreddit' ? 'Subreddit' : 'Hashtag'} cannot be empty`);
        return;
      }

      await updatePlatformSubreddit(sourceId, fieldValue, field);
      setSuccess(`${field === 'subreddit' ? 'Subreddit' : 'Hashtag'} updated successfully`);
      setEditingField(null);
      await loadPlatforms();
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to update ${field}`);
    }
  };

  const handleCancelField = () => {
    setEditingField(null);
    setFieldValue('');
  };

  const getStatusBadge = (status: string) => {
    const statusMap: Record<string, string> = {
      active: 'badge-success',
      paused: 'badge-warning',
      error: 'badge-danger',
      unknown: 'badge-info',
    };
    return statusMap[status] || 'badge-info';
  };

  const getConnectionStatus = (platform: PlatformStatus) => {
    if (!platform.enabled) return { text: 'Disabled', class: 'badge-warning' };
    if (platform.status === 'active') return { text: 'Connected', class: 'badge-success' };
    if (platform.status === 'error') return { text: 'Error', class: 'badge-danger' };
    return { text: 'Unknown', class: 'badge-info' };
  };

  const formatLastScraped = (timestamp?: number) => {
    if (!timestamp) return 'Never';
    const date = new Date(timestamp);
    const now = new Date();
    const diffMs = now.getTime() - date.getTime();
    const diffMins = Math.floor(diffMs / 60000);

    if (diffMins < 1) return 'Just now';
    if (diffMins < 60) return `${diffMins} min ago`;
    if (diffMins < 1440) return `${Math.floor(diffMins / 60)} hours ago`;
    return date.toLocaleDateString();
  };

  if (loading) {
    return <div className="loading">Loading platform configurations...</div>;
  }

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Platform Configuration</h1>
        <button className="btn btn-secondary" onClick={loadPlatforms}>
          Refresh
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      <div className="stats-grid">
        <div className="stat-card">
          <div className="stat-label">Total Platforms</div>
          <div className="stat-value">{platforms.length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Enabled</div>
          <div className="stat-value">{platforms.filter(p => p.enabled).length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Active</div>
          <div className="stat-value">{platforms.filter(p => p.status === 'active').length}</div>
        </div>
        <div className="stat-card">
          <div className="stat-label">Posts (24h)</div>
          <div className="stat-value">{platforms.reduce((sum, p) => sum + p.postsLast24h, 0).toLocaleString()}</div>
        </div>
      </div>

      <div className="admin-card">
        <h2>Platform Status</h2>
        {platforms.length === 0 ? (
          <div className="no-data">No platforms configured</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Platform</th>
                <th>Type</th>
                <th>Interval</th>
                <th>Connection</th>
                <th>Credentials</th>
                <th>Last Scraped</th>
                <th>Posts (24h)</th>
                <th>Subreddit/Hashtag</th>
                <th>Enabled</th>
              </tr>
            </thead>
            <tbody>
              {platforms.map((platform) => {
                const connectionStatus = getConnectionStatus(platform);
                return (
                  <tr key={platform.sourceId}>
                    <td>
                      <strong style={{ textTransform: 'capitalize' }}>{platform.platform}</strong>
                    </td>
                    <td>{platform.type}</td>
                    <td>{platform.scrapingInterval}</td>
                    <td>
                      <span className={`badge ${connectionStatus.class}`}>
                        {connectionStatus.text}
                      </span>
                    </td>
                    <td>
                      <span className={`badge ${platform.hasCredentials ? 'badge-success' : 'badge-warning'}`}>
                        {platform.hasCredentials ? 'Yes' : 'No'}
                      </span>
                    </td>
                    <td>{formatLastScraped(platform.lastScrapedAt)}</td>
                    <td>{platform.postsLast24h.toLocaleString()}</td>
                    <td>
                      {platform.platform === 'reddit' ? (
                        editingField === `${platform.sourceId}-subreddit` ? (
                          <div style={{ display: 'flex', gap: '0.25rem' }}>
                            <input
                              type="text"
                              value={fieldValue}
                              onChange={(e) => setFieldValue(e.target.value)}
                              placeholder="subreddit"
                              style={{ width: '100px', padding: '0.25rem' }}
                            />
                            <button
                              className="btn btn-small btn-success"
                              onClick={() => handleSaveField(platform.sourceId, 'subreddit')}
                            >
                              ✓
                            </button>
                            <button
                              className="btn btn-small btn-secondary"
                              onClick={handleCancelField}
                            >
                              ✕
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: 'flex', gap: '0.25rem', alignItems: 'center' }}>
                          <span>{platform.subreddit ? (demoMode ? '••••••••' : platform.subreddit) : '-'}</span>
                            <button
                              className="btn btn-small btn-secondary"
                              onClick={() => handleEditField(platform, 'subreddit')}
                            >
                              Edit
                            </button>
                          </div>
                        )
                      ) : platform.platform === 'twitter' ? (
                        editingField === `${platform.sourceId}-hashtag` ? (
                          <div style={{ display: 'flex', gap: '0.25rem' }}>
                            <input
                              type="text"
                              value={fieldValue}
                              onChange={(e) => setFieldValue(e.target.value)}
                              placeholder="hashtag"
                              style={{ width: '100px', padding: '0.25rem' }}
                            />
                            <button
                              className="btn btn-small btn-success"
                              onClick={() => handleSaveField(platform.sourceId, 'hashtag')}
                            >
                              ✓
                            </button>
                            <button
                              className="btn btn-small btn-secondary"
                              onClick={handleCancelField}
                            >
                              ✕
                            </button>
                          </div>
                        ) : (
                          <div style={{ display: 'flex', gap: '0.25rem', alignItems: 'center' }}>
                            <span>{platform.hashtag ? (demoMode ? '••••••••' : platform.hashtag) : '-'}</span>
                            <button
                              className="btn btn-small btn-secondary"
                              onClick={() => handleEditField(platform, 'hashtag')}
                            >
                              Edit
                            </button>
                          </div>
                        )
                      ) : (
                        '-'
                      )}
                    </td>
                    <td>
                      <label className="toggle-switch">
                        <input
                          type="checkbox"
                          checked={platform.enabled}
                          onChange={() => handleTogglePlatform(platform)}
                        />
                        <span className="toggle-slider"></span>
                      </label>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      <div className="admin-card">
        <h2>Platform Details</h2>
        <div style={{ display: 'grid', gap: '1rem' }}>
          {platforms.map((platform) => (
            <div key={platform.sourceId} style={{ padding: '1rem', backgroundColor: '#f8fafc', borderRadius: '4px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
                <h3 style={{ margin: 0, textTransform: 'capitalize' }}>{platform.platform}</h3>
                <span className={`badge ${getStatusBadge(platform.status)}`}>
                  {platform.status}
                </span>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '0.5rem', fontSize: '0.875rem', color: '#64748b' }}>
                <div>
                  <strong>Type:</strong> {platform.type}
                </div>
                <div>
                  <strong>Interval:</strong> {platform.scrapingInterval}
                </div>
                <div>
                  <strong>Posts (24h):</strong> {platform.postsLast24h.toLocaleString()}
                </div>
                <div>
                  <strong>Credentials:</strong> {platform.hasCredentials ? 'Configured' : 'Not configured'}
                </div>
                {platform.platform === 'reddit' && platform.subreddit && (
                  <div>
                    <strong>Subreddit:</strong> {demoMode ? '••••••••' : platform.subreddit}
                  </div>
                )}
                {platform.platform === 'twitter' && platform.hashtag && (
                  <div>
                    <strong>Hashtag:</strong> {demoMode ? '••••••••' : platform.hashtag}
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
