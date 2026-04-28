import { useState, useEffect } from 'react';
import type { Source, Platform } from '../../types';
import { fetchSources, createSource, updateSource, deleteSource, fetchTableConfig, searchTripAdvisorLocations } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import './Admin.css';

export function SourceManagement() {
  const [sources, setSources] = useState<Source[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingSource, setEditingSource] = useState<Source | null>(null);
  const [demoMode, setDemoMode] = useState(false);

  // Form state
  const [formData, setFormData] = useState({
    platform: 'twitter' as Platform,
    type: 'api' as 'api' | 'scraping',
    enabled: true,
    url: '',
    apiEndpoint: '',
    credentialId: '',
    subreddit: '',
    hashtag: '',
    locationId: '',
  });

  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const requireAdmin = useAdminGuard(setError);

  // Location search state
  const [showLocationSearch, setShowLocationSearch] = useState(false);
  const [locationQuery, setLocationQuery] = useState('');
  const [locationResults, setLocationResults] = useState<{ locationId: string; name: string; address: string; apiEndpoint: string }[]>([]);
  const [locationSearching, setLocationSearching] = useState(false);
  const [locationSearchError, setLocationSearchError] = useState<string | null>(null);

  useEffect(() => {
    loadSources();
    fetchTableConfig().then(c => setDemoMode(c.demoMode)).catch(() => {});
  }, []);

  const loadSources = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchSources();
      setSources(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load sources');
    } finally {
      setLoading(false);
    }
  };

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (formData.type === 'scraping' && !formData.url) {
      errors.url = 'URL is required for scraping type';
    }

    if (formData.type === 'api' && !formData.apiEndpoint) {
      errors.apiEndpoint = 'API endpoint is required for API type';
    }

    if (formData.platform === 'reddit' && !formData.subreddit) {
      errors.subreddit = 'Subreddit is required for Reddit sources';
    }

    if (formData.platform === 'twitter' && !formData.hashtag) {
      errors.hashtag = 'Hashtag is required for Twitter sources';
    }

    if (formData.platform === 'tripadvisor' && !formData.apiEndpoint) {
      errors.apiEndpoint = 'API endpoint is required for TripAdvisor sources';
    }

    if (formData.platform === 'tripadvisor' && !formData.locationId) {
      errors.locationId = 'Location ID is required for TripAdvisor sources';
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const handleLocationSearch = async () => {
    if (!locationQuery.trim()) return;
    setLocationSearching(true);
    setLocationSearchError(null);
    try {
      const results = await searchTripAdvisorLocations(locationQuery.trim());
      setLocationResults(results);
      if (results.length === 0) setLocationSearchError('No locations found. Try a different search term.');
    } catch (err) {
      setLocationSearchError(err instanceof Error ? err.message : 'Search failed');
    } finally {
      setLocationSearching(false);
    }
  };

  const handleSelectLocation = (result: { locationId: string; name: string; address: string; apiEndpoint: string }) => {
    setFormData({ ...formData, locationId: result.locationId, apiEndpoint: result.apiEndpoint });
    setShowLocationSearch(false);
    setLocationQuery('');
    setLocationResults([]);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requireAdmin()) return;
    if (!validateForm()) return;

    try {
      setError(null);
      setSuccess(null);

      // Filter out empty string values to avoid sending them to the API
      const cleanedData = Object.fromEntries(
        Object.entries(formData).filter(([_, value]) => value !== '')
      );

      if (editingSource) {
        await updateSource(editingSource.sourceId, cleanedData);
        setSuccess('Source updated successfully');
      } else {
        await createSource(cleanedData);
        setSuccess('Source created successfully');
      }

      await loadSources();
      handleCancel();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save source');
    }
  };

  const handleEdit = (source: Source) => {
    if (!requireAdmin()) return;
    setEditingSource(source);
    setFormData({
      platform: source.platform,
      type: source.type,
      enabled: source.enabled,
      url: source.url || '',
      apiEndpoint: source.apiEndpoint || '',
      credentialId: source.credentialId || '',
      subreddit: source.subreddit || '',
      hashtag: source.hashtag || '',
      locationId: source.locationId || '',
    });
    setShowForm(true);
  };

  const handleDelete = async (sourceId: string) => {
    if (!requireAdmin()) return;
    if (!window.confirm('Are you sure you want to delete this source?')) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);
      await deleteSource(sourceId);
      setSuccess('Source deleted successfully');
      await loadSources();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete source');
    }
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingSource(null);
    setFormData({
      platform: 'twitter',
      type: 'api',
      enabled: true,
      url: '',
      apiEndpoint: '',
      credentialId: '',
      subreddit: '',
      hashtag: '',
      locationId: '',
    });
    setValidationErrors({});
  };

  const handleToggleEnabled = async (source: Source) => {
    if (!requireAdmin()) return;
    try {
      setError(null);
      setSuccess(null);
      await updateSource(source.sourceId, { enabled: !source.enabled });
      setSuccess(`Source ${source.enabled ? 'disabled' : 'enabled'} successfully`);
      await loadSources();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle source');
    }
  };

  if (loading) {
    return <div className="loading">Loading sources...</div>;
  }

  return (
    <>
    <div className="admin-container">
      <div className="admin-header">
        <h1>Source Management</h1>
        {!showForm && (
          <button className="btn btn-primary" onClick={() => setShowForm(true)}>
            Add Source
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      {showForm && (
        <div className="admin-card">
          <h2>{editingSource ? 'Edit Source' : 'Add New Source'}</h2>
          <form onSubmit={handleSubmit} className="admin-form">
            <div className="form-row">
              <div className="form-group">
                <label>Platform *</label>
                <select
                  value={formData.platform}
                  onChange={(e) => setFormData({ ...formData, platform: e.target.value as Platform })}
                  required
                >
                  <option value="twitter">Twitter</option>
                  <option value="reddit">Reddit</option>
                  <option value="tripadvisor">TripAdvisor</option>
                </select>
              </div>

              <div className="form-group">
                <label>Type *</label>
                <select
                  value={formData.type}
                  onChange={(e) => setFormData({ ...formData, type: e.target.value as 'api' | 'scraping' })}
                  required
                >
                  <option value="api">API</option>
                  <option value="scraping">Scraping</option>
                </select>
              </div>
            </div>

            {formData.type === 'scraping' && (
              <div className="form-group">
                <label>URL *</label>
                <input
                  type="url"
                  value={formData.url}
                  onChange={(e) => setFormData({ ...formData, url: e.target.value })}
                  placeholder="https://example.com"
                  required={formData.type === 'scraping'}
                />
                {validationErrors.url && <div className="validation-error">{validationErrors.url}</div>}
              </div>
            )}

            {formData.type === 'api' && (
              <div className="form-group">
                <label>API Endpoint *</label>
                <input
                  type="url"
                  value={formData.apiEndpoint}
                  onChange={(e) => setFormData({ ...formData, apiEndpoint: e.target.value })}
                  placeholder="https://api.example.com/v1"
                  required={formData.type === 'api'}
                />
                {validationErrors.apiEndpoint && <div className="validation-error">{validationErrors.apiEndpoint}</div>}
              </div>
            )}

            {formData.platform === 'reddit' && (
              <div className="form-group">
                <label>Subreddit *</label>
                <input
                  type="text"
                  value={formData.subreddit}
                  onChange={(e) => setFormData({ ...formData, subreddit: e.target.value })}
                  placeholder="programming"
                  required={formData.platform === 'reddit'}
                />
                {validationErrors.subreddit && <div className="validation-error">{validationErrors.subreddit}</div>}
              </div>
            )}

            {formData.platform === 'twitter' && (
              <div className="form-group">
                <label>Hashtag *</label>
                <input
                  type="text"
                  value={formData.hashtag}
                  onChange={(e) => setFormData({ ...formData, hashtag: e.target.value })}
                  placeholder="Bitcoin"
                  required={formData.platform === 'twitter'}
                />
                {validationErrors.hashtag && <div className="validation-error">{validationErrors.hashtag}</div>}
              </div>
            )}

            {formData.platform === 'tripadvisor' && (
              <div className="form-group">
                <label>Location ID *</label>
                <div className="input-with-button">
                  <input
                    type="text"
                    value={formData.locationId}
                    onChange={(e) => setFormData({ ...formData, locationId: e.target.value })}
                    placeholder="208453"
                    required={formData.platform === 'tripadvisor'}
                  />
                  <button type="button" className="btn btn-secondary" onClick={() => setShowLocationSearch(true)}>
                    🔍 Lookup
                  </button>
                </div>
                <small className="form-help">Enter the TripAdvisor location ID, or use Lookup to search by name</small>
                {validationErrors.locationId && <div className="validation-error">{validationErrors.locationId}</div>}
              </div>
            )}

            <div className="form-group">
              <label>Credential ID</label>
              <input
                type="text"
                value={formData.credentialId}
                onChange={(e) => setFormData({ ...formData, credentialId: e.target.value })}
                placeholder="{ProjectName}/prod/platform-xxxxx"
              />
              <small className="form-help">Enter the credential ID from Credentials Management (optional)</small>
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

            <div className="form-actions">
              <button type="button" className="btn btn-secondary" onClick={handleCancel}>
                Cancel
              </button>
              <button type="submit" className="btn btn-primary">
                {editingSource ? 'Update' : 'Create'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="admin-card">
        <h2>Sources ({sources.length})</h2>
        {sources.length === 0 ? (
          <div className="no-data">No sources configured</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Platform</th>
                <th>Type</th>
                <th>Interval</th>
                <th>Status</th>
                <th>Enabled</th>
                <th>Subreddit/Hashtag/Location</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {sources.map((source) => (
                <tr key={source.sourceId}>
                  <td>{source.platform}</td>
                  <td>{source.type}</td>
                  <td>{source.scrapingInterval}</td>
                  <td>
                    <span className={`badge ${source.status === 'active' ? 'badge-success' : 'badge-warning'}`}>
                      {source.status}
                    </span>
                  </td>
                  <td>
                    <label className="toggle-switch">
                      <input
                        type="checkbox"
                        checked={source.enabled}
                        onChange={() => handleToggleEnabled(source)}
                        disabled={false}
                      />
                      <span className="toggle-slider"></span>
                    </label>
                  </td>
                  <td>{source.subreddit || source.hashtag || source.locationId
                    ? (demoMode ? '••••••••' : (source.subreddit || source.hashtag || source.locationId))
                    : '-'}
                  </td>
                  <td>
                    <div className="action-buttons">
                        <button className="btn btn-small btn-secondary" onClick={() => handleEdit(source)}>
                          Edit
                        </button>
                        <button className="btn btn-small btn-danger" onClick={() => handleDelete(source.sourceId)}>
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

      {/* TripAdvisor Location Search Modal */}
      {showLocationSearch && (
        <div className="modal-overlay" onClick={() => setShowLocationSearch(false)}>
          <div className="modal-content" style={{ maxWidth: '600px', width: '90%' }} onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Search TripAdvisor Location</h3>
              <button className="modal-close" onClick={() => setShowLocationSearch(false)}>×</button>
            </div>
            <div className="modal-body">
              <div className="location-search-bar">
                <input
                  type="text"
                  value={locationQuery}
                  onChange={(e) => setLocationQuery(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleLocationSearch()}
                  placeholder="e.g. Grand Hotel Downtown"
                  autoFocus
                />
                <button
                  className="btn btn-primary"
                  onClick={handleLocationSearch}
                  disabled={locationSearching || !locationQuery.trim()}
                >
                  {locationSearching ? 'Searching...' : 'Search'}
                </button>
              </div>

              {locationSearchError && (
                <div className="error" style={{ marginTop: '1rem' }}>{locationSearchError}</div>
              )}

              {locationResults.length > 0 && (
                <div className="location-results">
                  {locationResults.map((result) => (
                    <div
                      key={result.locationId}
                      className="location-result-item"
                      onClick={() => handleSelectLocation(result)}
                    >
                      <div className="location-result-name">{result.name}</div>
                      <div className="location-result-meta">
                        <span className="location-result-address">{result.address}</span>
                        <span className="location-result-id">ID: {result.locationId}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
