import { useState, useEffect } from 'react';
import type { Credential } from '../../types';
import { fetchCredentials, createCredential, updateCredential, deleteCredential } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import './Admin.css';

export function CredentialManagement({ readOnly = false }: { readOnly?: boolean }) {
  const [credentials, setCredentials] = useState<Credential[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingCredential, setEditingCredential] = useState<Credential | null>(null);

  // Form state
  const [formData, setFormData] = useState({
    platform: '',
    credentialType: '',
    credentialValue: '',
  });

  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const requireAdmin = useAdminGuard(setError);

  useEffect(() => {
    loadCredentials();
  }, []);

  const loadCredentials = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchCredentials();
      setCredentials(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load credentials');
    } finally {
      setLoading(false);
    }
  };

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (!formData.platform.trim()) {
      errors.platform = 'Platform is required';
    }

    if (!formData.credentialType.trim()) {
      errors.credentialType = 'Credential type is required';
    }

    if (!formData.credentialValue.trim()) {
      errors.credentialValue = 'Credential value is required';
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requireAdmin()) return;
    if (!validateForm()) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);

      if (editingCredential) {
        await updateCredential(editingCredential.credentialId, formData);
        setSuccess('Credential updated successfully');
      } else {
        await createCredential(formData);
        setSuccess('Credential created successfully');
      }

      await loadCredentials();
      handleCancel();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save credential');
    }
  };

  const handleEdit = (credential: Credential) => {
    if (!requireAdmin()) return;
    setEditingCredential(credential);
    setFormData({
      platform: credential.platform,
      credentialType: credential.credentialType,
      credentialValue: '', // Don't populate for security
    });
    setShowForm(true);
  };

  const handleDelete = async (credentialId: string) => {
    if (!requireAdmin()) return;
    if (!confirm('Are you sure you want to delete this credential? This action can be recovered within 7 days.')) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);
      await deleteCredential(credentialId);
      setSuccess('Credential deleted successfully (recoverable for 7 days)');
      await loadCredentials();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete credential');
    }
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingCredential(null);
    setFormData({
      platform: '',
      credentialType: '',
      credentialValue: '',
    });
    setValidationErrors({});
  };

  const maskCredential = (value: string): string => {
    if (!value || value === '****') return '****';
    if (value.length < 8) return '****';
    return `${value.slice(0, 4)}...${value.slice(-4)}`;
  };

  if (loading) {
    return <div className="loading">Loading credentials...</div>;
  }

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Credential Management</h1>
        {!showForm && !readOnly && (
          <button className="btn btn-primary" onClick={() => setShowForm(true)}>
            Add Credential
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      <div className="admin-card">
        <div className="badge badge-warning" style={{ marginBottom: '1rem' }}>
          ⚠️ All credential access is audit logged for security
        </div>
      </div>

      {showForm && (
        <div className="admin-card">
          <h2>{editingCredential ? 'Edit Credential' : 'Add New Credential'}</h2>
          <form onSubmit={handleSubmit} className="admin-form">
            <div className="form-group">
              <label>Platform *</label>
              <select
                value={formData.platform}
                onChange={(e) => setFormData({ ...formData, platform: e.target.value })}
                required
              >
                <option value="">Select platform...</option>
                <option value="twitter">Twitter</option>
                <option value="reddit">Reddit</option>
                <option value="tripadvisor">TripAdvisor</option>
              </select>
              {validationErrors.platform && <div className="validation-error">{validationErrors.platform}</div>}
            </div>

            <div className="form-group">
              <label>Credential Type *</label>
              <select
                value={formData.credentialType}
                onChange={(e) => setFormData({ ...formData, credentialType: e.target.value })}
                required
              >
                <option value="">Select type...</option>
                <option value="oauth_token">OAuth Token</option>
                <option value="api_key">API Key</option>
                <option value="bearer_token">Bearer Token</option>
                <option value="access_token">Access Token</option>
                <option value="client_secret">Client Secret</option>
              </select>
              {validationErrors.credentialType && <div className="validation-error">{validationErrors.credentialType}</div>}
            </div>

            <div className="form-group">
              <label>Credential Value *</label>
              <input
                type="password"
                value={formData.credentialValue}
                onChange={(e) => setFormData({ ...formData, credentialValue: e.target.value })}
                placeholder={editingCredential ? 'Leave empty to keep current value' : 'Enter credential value'}
                required={!editingCredential}
              />
              {validationErrors.credentialValue && <div className="validation-error">{validationErrors.credentialValue}</div>}
              <small style={{ color: '#64748b' }}>
                {editingCredential ? 'Only enter a new value if you want to update it' : 'This value will be encrypted and stored securely'}
              </small>
            </div>

            <div className="form-actions">
              <button type="button" className="btn btn-secondary" onClick={handleCancel}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary">
                {editingCredential ? 'Update' : 'Create'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="admin-card">
        <h2>Credentials ({credentials.length})</h2>
        {credentials.length === 0 ? (
          <div className="no-data">No credentials configured</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Credential ID</th>
                <th>Platform</th>
                <th>Type</th>
                <th>Value</th>
                <th>Created</th>
                <th>Updated</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {credentials.map((credential) => (
                <tr key={credential.credentialId}>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                      <code style={{ fontSize: '0.75rem', padding: '0.25rem 0.5rem', backgroundColor: '#f1f5f9', borderRadius: '4px', maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                        {credential.credentialId}
                      </code>
                      <button
                        className="btn btn-small btn-secondary"
                        onClick={() => {
                          navigator.clipboard.writeText(credential.credentialId);
                          setSuccess('Credential ID copied to clipboard');
                          setTimeout(() => setSuccess(null), 2000);
                        }}
                        title="Copy credential ID"
                      >
                        Copy
                      </button>
                    </div>
                  </td>
                  <td>{credential.platform}</td>
                  <td>{credential.credentialType}</td>
                  <td>
                    <span className="masked-value">{maskCredential(credential.credentialValue)}</span>
                  </td>
                  <td>
                    {credential.createdAt ? new Date(credential.createdAt).toLocaleDateString() : '-'}
                  </td>
                  <td>
                    {credential.updatedAt ? new Date(credential.updatedAt).toLocaleDateString() : '-'}
                  </td>
                  <td>
                    {!readOnly && (
                      <div className="action-buttons">
                        <button className="btn btn-small btn-secondary" onClick={() => handleEdit(credential)}>
                          Edit
                        </button>
                        <button className="btn btn-small btn-danger" onClick={() => handleDelete(credential.credentialId)}>
                          Delete
                        </button>
                      </div>
                    )}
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
