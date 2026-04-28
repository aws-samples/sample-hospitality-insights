import { useState, useEffect } from 'react';
import type { Keyword } from '../../types';
import { fetchKeywords, createKeyword, updateKeyword, deleteKeyword } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import './Admin.css';

export function KeywordManagement({ readOnly = false }: { readOnly?: boolean }) {
  const [keywords, setKeywords] = useState<Keyword[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [editingKeyword, setEditingKeyword] = useState<Keyword | null>(null);
  const [filterType, setFilterType] = useState<'all' | 'keyword' | 'hashtag'>('all');

  // Form state
  const [formData, setFormData] = useState({
    type: 'keyword' as 'keyword' | 'hashtag',
    value: '',
    category: 'general',
    enabled: true,
  });

  const [validationErrors, setValidationErrors] = useState<Record<string, string>>({});
  const requireAdmin = useAdminGuard(setError);

  useEffect(() => {
    loadKeywords();
  }, []);

  const loadKeywords = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchKeywords();
      setKeywords(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load keywords');
    } finally {
      setLoading(false);
    }
  };

  const validateForm = (): boolean => {
    const errors: Record<string, string> = {};

    if (!formData.value.trim()) {
      errors.value = 'Value is required';
    } else {
      const value = formData.value.trim();
      
      if (formData.type === 'hashtag') {
        const cleanValue = value.replace(/^#/, '');
        if (!/^[a-zA-Z0-9_]+$/.test(cleanValue)) {
          errors.value = 'Hashtag can only contain letters, numbers, and underscores';
        }
      } else {
        if (!/^[a-zA-Z0-9_ ]+$/.test(value)) {
          errors.value = 'Keyword can only contain letters, numbers, spaces, and underscores';
        }
      }
    }

    if (!formData.category.trim()) {
      errors.category = 'Category is required';
    } else if (!/^[a-zA-Z0-9_ ]+$/.test(formData.category)) {
      errors.category = 'Category can only contain letters, numbers, spaces, and underscores';
    }

    setValidationErrors(errors);
    return Object.keys(errors).length === 0;
  };

  const normalizeHashtag = (value: string): string => {
    const trimmed = value.trim();
    if (formData.type === 'hashtag' && !trimmed.startsWith('#')) {
      return `#${trimmed}`;
    }
    return trimmed;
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

      const submitData = {
        ...formData,
        value: normalizeHashtag(formData.value),
      };

      if (editingKeyword) {
        await updateKeyword(editingKeyword.keywordId, submitData);
        setSuccess('Keyword updated successfully');
      } else {
        await createKeyword(submitData);
        setSuccess('Keyword created successfully');
      }

      await loadKeywords();
      handleCancel();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save keyword');
    }
  };

  const handleEdit = (keyword: Keyword) => {
    if (!requireAdmin()) return;
    setEditingKeyword(keyword);
    setFormData({
      type: keyword.type,
      value: keyword.value,
      category: keyword.category,
      enabled: keyword.enabled,
    });
    setShowForm(true);
  };

  const handleDelete = async (keywordId: string) => {
    if (!requireAdmin()) return;
    if (!confirm('Are you sure you want to delete this keyword?')) {
      return;
    }

    try {
      setError(null);
      setSuccess(null);
      await deleteKeyword(keywordId);
      setSuccess('Keyword deleted successfully');
      await loadKeywords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to delete keyword');
    }
  };

  const handleCancel = () => {
    setShowForm(false);
    setEditingKeyword(null);
    setFormData({
      type: 'keyword',
      value: '',
      category: 'general',
      enabled: true,
    });
    setValidationErrors({});
  };

  const handleToggleEnabled = async (keyword: Keyword) => {
    if (!requireAdmin()) return;
    try {
      setError(null);
      await updateKeyword(keyword.keywordId, { enabled: !keyword.enabled });
      await loadKeywords();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to toggle keyword');
    }
  };

  const filteredKeywords = keywords.filter(k => {
    if (filterType === 'all') return true;
    return k.type === filterType;
  });

  if (loading) {
    return <div className="loading">Loading keywords...</div>;
  }

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Keyword & Hashtag Management</h1>
        {!showForm && !readOnly && (
          <button className="btn btn-primary" onClick={() => setShowForm(true)}>
            Add Keyword/Hashtag
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      {showForm && (
        <div className="admin-card">
          <h2>{editingKeyword ? 'Edit Keyword/Hashtag' : 'Add New Keyword/Hashtag'}</h2>
          <form onSubmit={handleSubmit} className="admin-form">
            <div className="form-row">
              <div className="form-group">
                <label>Type *</label>
                <select
                  value={formData.type}
                  onChange={(e) => setFormData({ ...formData, type: e.target.value as 'keyword' | 'hashtag' })}
                  required
                  disabled={!!editingKeyword}
                >
                  <option value="keyword">Keyword</option>
                  <option value="hashtag">Hashtag</option>
                </select>
              </div>

              <div className="form-group">
                <label>Category *</label>
                <input
                  type="text"
                  value={formData.category}
                  onChange={(e) => setFormData({ ...formData, category: e.target.value })}
                  placeholder="e.g., brand, product, competitor"
                  required
                />
                {validationErrors.category && <div className="validation-error">{validationErrors.category}</div>}
              </div>
            </div>

            <div className="form-group">
              <label>Value *</label>
              <input
                type="text"
                value={formData.value}
                onChange={(e) => setFormData({ ...formData, value: e.target.value })}
                placeholder={formData.type === 'hashtag' ? '#example or example' : 'example keyword'}
                required
              />
              {validationErrors.value && <div className="validation-error">{validationErrors.value}</div>}
              <small style={{ color: '#64748b' }}>
                {formData.type === 'hashtag' 
                  ? 'Hashtags will automatically be prefixed with # if not provided'
                  : 'Keywords can contain letters, numbers, spaces, and underscores'}
              </small>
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
                {editingKeyword ? 'Update' : 'Create'}
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="admin-card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <h2>Keywords & Hashtags ({filteredKeywords.length})</h2>
          <div className="filter-group">
            <label>Filter:</label>
            <select value={filterType} onChange={(e) => setFilterType(e.target.value as any)}>
              <option value="all">All</option>
              <option value="keyword">Keywords Only</option>
              <option value="hashtag">Hashtags Only</option>
            </select>
          </div>
        </div>

        {filteredKeywords.length === 0 ? (
          <div className="no-data">No keywords or hashtags configured</div>
        ) : (
          <table className="admin-table">
            <thead>
              <tr>
                <th>Type</th>
                <th>Value</th>
                <th>Category</th>
                <th>Match Count</th>
                <th>Enabled</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredKeywords.map((keyword) => (
                <tr key={keyword.keywordId}>
                  <td>
                    <span className={`badge ${keyword.type === 'hashtag' ? 'badge-info' : 'badge-success'}`}>
                      {keyword.type}
                    </span>
                  </td>
                  <td>
                    <strong>{keyword.value}</strong>
                  </td>
                  <td>{keyword.category}</td>
                  <td>{keyword.matchCount.toLocaleString()}</td>
                  <td>
                    <label className="toggle-switch">
                      <input
                        type="checkbox"
                        checked={keyword.enabled}
                        onChange={() => !readOnly && handleToggleEnabled(keyword)}
                        disabled={readOnly}
                      />
                      <span className="toggle-slider"></span>
                    </label>
                  </td>
                  <td>
                    {!readOnly && (
                      <div className="action-buttons">
                        <button className="btn btn-small btn-secondary" onClick={() => handleEdit(keyword)}>
                          Edit
                        </button>
                        <button className="btn btn-small btn-danger" onClick={() => handleDelete(keyword.keywordId)}>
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
