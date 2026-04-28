import { useState, useEffect } from 'react';
import type { AlertConfig as AlertConfigType } from '../../types';
import { fetchAlertConfigs, createAlertConfig, updateAlertConfig, deleteAlertConfig } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import './Admin.css';

export function AlertConfig({ readOnly = false }: { readOnly?: boolean }) {
  const [configs, setConfigs] = useState<AlertConfigType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingConfig, setEditingConfig] = useState<AlertConfigType | null>(null);
  const requireAdmin = useAdminGuard(setError);

  // Form state
  const [formData, setFormData] = useState({
    name: '',
    enabled: true,
    threshold: {
      negativeSentimentPercentage: 10,
      timeWindowMinutes: 120,
      minimumPosts: 1,
    },
    snsTopicArn: '',
  });

  useEffect(() => {
    loadConfigs();
  }, []);

  const loadConfigs = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchAlertConfigs();
      setConfigs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load alert configurations');
    } finally {
      setLoading(false);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requireAdmin()) return;
    if (!formData.name.trim()) {
      setError('Configuration name is required');
      return;
    }

    try {
      setError(null);
      setSuccess(null);

      if (editingConfig) {
        await updateAlertConfig(editingConfig.configId, formData);
        setSuccess('Alert configuration updated successfully');
      } else {
        await createAlertConfig(formData);
        setSuccess('Alert configuration created successfully');
      }

      await loadConfigs();
      handleCancel();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save alert configuration');
    }
  };

  const handleEdit = (config: AlertConfigType) => {
    if (!requireAdmin()) return;
    setEditingConfig(config);
    setFormData({
      name: config.name,
      enabled: config.enabled,
      threshold: { ...config.threshold },
      snsTopicArn: config.snsTopicArn || '',
    });
    setShowForm(true);
  };

  const handleDelete = async (configId: string) => {
    if (!requireAdmin()) return;
    if (!confirm('Are you sure you want to delete this alert configuration?')) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);
      await deleteAlertConfig(configId);
      setSuccess('Alert configuration deleted successfully');
      await loadConfigs();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete alert configuration');
    }
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingConfig(null);
    setFormData({
      name: '',
      enabled: true,
      threshold: {
        negativeSentimentPercentage: 10,
        timeWindowMinutes: 120,
        minimumPosts: 1,
      },
      snsTopicArn: '',
    });
  };

  if (loading) {
    return <div className="loading">Loading alert configurations...</div>;
  }

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Alert Configuration</h1>
        {!showForm && (
          <button className="btn btn-primary" onClick={() => setShowForm(true)}>
            Add Configuration
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      {showForm && (
        <div className="admin-card">
          <h2>{editingConfig ? 'Edit Alert Configuration' : 'Add New Alert Configuration'}</h2>
          <form onSubmit={handleSubmit} className="admin-form">
            <div className="form-group">
              <label>Configuration Name *</label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                placeholder="e.g., Default Alert Rules"
                required
              />
            </div>

            <div className="form-group">
              <label>
                <input
                  type="checkbox"
                  checked={formData.enabled}
                  onChange={(e) => setFormData({ ...formData, enabled: e.target.checked })}
                />
                {' '}Enabled
              </label>
            </div>

            <h3 className="form-section-header">Threshold Settings</h3>

            <div className="form-row">
              <div className="form-group">
                <label>Negative Sentiment % *</label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={formData.threshold.negativeSentimentPercentage}
                  onChange={(e) => setFormData({
                    ...formData,
                    threshold: { ...formData.threshold, negativeSentimentPercentage: Number(e.target.value) }
                  })}
                  required
                />
                <small className="form-help-text">Trigger alert when negative sentiment exceeds this %</small>
              </div>

              <div className="form-group">
                <label>Time Window (minutes) *</label>
                <input
                  type="number"
                  min="1"
                  value={formData.threshold.timeWindowMinutes}
                  onChange={(e) => setFormData({
                    ...formData,
                    threshold: { ...formData.threshold, timeWindowMinutes: Number(e.target.value) }
                  })}
                  required
                />
                <small className="form-help-text">Time window for analysis</small>
              </div>
            </div>

            <div className="form-group">
              <label>Minimum Posts *</label>
              <input
                type="number"
                min="1"
                value={formData.threshold.minimumPosts}
                onChange={(e) => setFormData({
                  ...formData,
                  threshold: { ...formData.threshold, minimumPosts: Number(e.target.value) }
                })}
                required
              />
              <small className="form-help-text">Minimum posts required to trigger alert</small>
            </div>

            <h3 className="form-section-header">SNS Notification</h3>

            <div className="form-group">
              <label>SNS Topic ARN (Optional)</label>
              <input
                type="text"
                value={formData.snsTopicArn}
                onChange={(e) => setFormData({ ...formData, snsTopicArn: e.target.value })}
                placeholder="arn:aws:sns:us-east-1:123456789012:{ProjectName}-alerts-prod"
              />
              <small className="form-help-text">Leave empty to use default topic. Outage alerts always trigger immediately.</small>
            </div>

            <div className="form-actions">
              <button type="button" className="btn btn-secondary" onClick={handleCancel}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary">
                {editingConfig ? 'Update' : 'Create'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="admin-card">
        <h2>Alert Configurations ({configs.length})</h2>
        {configs.length === 0 ? (
          <div className="no-data">No alert configurations found</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Enabled</th>
                <th>Negative %</th>
                <th>Time Window</th>
                <th>Min Posts</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {configs.map((config) => (
                <tr key={config.configId}>
                  <td><strong>{config.name}</strong></td>
                  <td>
                    <span className={`badge ${config.enabled ? 'badge-success' : 'badge-danger'}`}>
                      {config.enabled ? 'Yes' : 'No'}
                    </span>
                  </td>
                  <td>{config.threshold.negativeSentimentPercentage}%</td>
                  <td>{config.threshold.timeWindowMinutes} min</td>
                  <td>{config.threshold.minimumPosts}</td>
                  <td>
                    <div className="action-buttons">
                      <button className="btn btn-small btn-secondary" onClick={() => handleEdit(config)}>
                        Edit
                      </button>
                      <button className="btn btn-small btn-danger" onClick={() => handleDelete(config.configId)}>
                        Delete
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>
    </div>
  );
}
