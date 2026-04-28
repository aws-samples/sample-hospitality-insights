import { useState, useEffect, useRef } from 'react';
import type { BrandConfig as BrandConfigType } from '../../types';
import { fetchBrandConfig, updateBrandConfig, uploadLogo } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';
import logo from '../../assets/images/logo.png';
import './Admin.css';

export function BrandConfig() {
  const [config, setConfig] = useState<BrandConfigType | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [editing, setEditing] = useState(false);
  const [uploading, setUploading] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Form state
  const [formData, setFormData] = useState({
    brandName: '',
    companyName: '',
    aliases: [] as string[],
    appTitle: '',
    logoUrl: '',
  });

  const [newAlias, setNewAlias] = useState('');
  const [logoPreview, setLogoPreview] = useState<string | null>(null);
  const [useDefaults, setUseDefaults] = useState(false);
  const requireAdmin = useAdminGuard(setError);

  useEffect(() => {
    loadConfig();
  }, []);

  const loadConfig = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchBrandConfig();
      setConfig(data);
      setFormData({
        brandName: data.brandName || '',
        companyName: data.companyName || '',
        aliases: data.aliases || [],
        appTitle: data.appTitle || '',
        logoUrl: data.logoUrl || '',
      });
      setLogoPreview(data.logoUrl || null);
      setUseDefaults(!data.appTitle && !data.logoUrl);
    } catch (err) {
      setConfig(null);
      setUseDefaults(true);
      setEditing(true);
    } finally {
      setLoading(false);
    }
  };

  const handleLogoSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (!requireAdmin()) return;
    const file = e.target.files?.[0];
    if (!file) return;

    // Show local preview immediately
    const objectUrl = URL.createObjectURL(file);
    setLogoPreview(objectUrl);

    try {
      setUploading(true);
      setError(null);
      const { key } = await uploadLogo(file);
      const publicUrl = window.location.origin + '/' + key;
      setFormData(prev => ({ ...prev, logoUrl: publicUrl }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload logo');
      setLogoPreview(formData.logoUrl || null);
    } finally {
      setUploading(false);
    }
  };

  const handleResetToDefault = async () => {
    if (!requireAdmin()) return;
    try {
      setError(null);
      setSuccess(null);
      const updated = await updateBrandConfig({
        ...formData,
        appTitle: '',
        logoUrl: '',
      });
      setConfig(updated);
      setFormData(prev => ({ ...prev, appTitle: '', logoUrl: '' }));
      setLogoPreview(null);
      setSuccess('Reset to default title and logo');
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to reset to defaults');
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!requireAdmin()) return;
    if (!formData.brandName.trim()) {
      setError('Brand name is required');
      return;
    }

    if (!formData.companyName.trim()) {
      setError('Company name is required');
      return;
    }

    const logoChanged = formData.logoUrl !== (config?.logoUrl || '');

    try {
      setError(null);
      setSuccess(null);
      await updateBrandConfig(formData);
      if (logoChanged) {
        window.location.reload();
        return;
      }
      setSuccess('Brand configuration saved successfully');
      await loadConfig();
      setEditing(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save brand configuration');
    }
  };

  const handleAddAlias = () => {
    const alias = newAlias.trim();
    if (!alias) return;
    if (formData.aliases.includes(alias)) {
      setError('This alias already exists');
      return;
    }
    setFormData({ ...formData, aliases: [...formData.aliases, alias] });
    setNewAlias('');
    setError(null);
  };

  const handleRemoveAlias = (index: number) => {
    setFormData({ ...formData, aliases: formData.aliases.filter((_, i) => i !== index) });
  };

  const handleCancel = () => {
    if (config) {
      setFormData({
        brandName: config.brandName || '',
        companyName: config.companyName || '',
        aliases: config.aliases || [],
        appTitle: config.appTitle || '',
        logoUrl: config.logoUrl || '',
      });
      setLogoPreview(config.logoUrl || null);
      setUseDefaults(!config.appTitle && !config.logoUrl);
      setEditing(false);
    }
    setError(null);
  };

  if (loading) {
    return <div className="loading">Loading brand configuration...</div>;
  }

  const currentLogoSrc = logoPreview || logo;
  const displayLogoSrc = config?.logoUrl || logo;

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Brand Configuration</h1>
        {!editing && config && (
          <button className="btn btn-primary" onClick={() => setEditing(true)}>
            Edit Configuration
          </button>
        )}
      </div>

      {error && <div className="error">{error}</div>}
      {success && <div className="success">{success}</div>}

      <div className="admin-card">
        {editing ? (
          <>
            <h2>Brand Settings</h2>
            <form onSubmit={handleSubmit} className="admin-form">

              <div style={{ marginBottom: '1rem' }}>
                <div style={{ fontWeight: 500, color: '#475569', fontSize: '0.875rem', marginBottom: '0.5rem' }}>Display</div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                  <div
                    style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
                    onClick={() => { setUseDefaults(true); setFormData(prev => ({ ...prev, appTitle: '', logoUrl: '' })); setLogoPreview(null); }}
                  >
                    <input type="radio" name="displayMode" checked={useDefaults} onChange={() => {}} style={{ cursor: 'pointer', flexShrink: 0, margin: 0 }} />
                    <img src={logo} alt="Default logo" style={{ height: '24px', width: '24px', objectFit: 'contain', background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', borderRadius: '4px', padding: '2px', flexShrink: 0 }} />
                    <span style={{ color: '#334155', fontSize: '0.875rem' }}>Default — "Hospitality Insights" + AWS logo</span>
                  </div>
                  <div
                    style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', cursor: 'pointer' }}
                    onClick={() => setUseDefaults(false)}
                  >
                    <input type="radio" name="displayMode" checked={!useDefaults} onChange={() => {}} style={{ cursor: 'pointer', flexShrink: 0, margin: 0 }} />
                    <img src={currentLogoSrc} alt="Custom logo" style={{ height: '24px', width: '24px', objectFit: 'contain', background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', borderRadius: '4px', padding: '2px', flexShrink: 0 }} />
                    <span style={{ color: '#334155', fontSize: '0.875rem' }}>Custom title &amp; logo</span>
                  </div>
                </div>
              </div>

              {!useDefaults && (
                <>
                  <div className="form-group">
                    <label>App Title</label>
                    <input
                      type="text"
                      value={formData.appTitle}
                      onChange={(e) => setFormData({ ...formData, appTitle: e.target.value })}
                      placeholder="Hospitality Insights"
                    />
                    <small style={{ color: '#64748b' }}>The title shown in the top-left navbar.</small>
                  </div>

                  <div className="form-group">
                    <label>App Logo</label>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '1rem', marginBottom: '0.5rem' }}>
                      <img
                        src={currentLogoSrc}
                        alt="Logo preview"
                        style={{ height: '40px', width: '40px', objectFit: 'contain', background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', borderRadius: '6px', padding: '4px' }}
                      />
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => fileInputRef.current?.click()}
                        disabled={uploading}
                      >
                        {uploading ? 'Uploading...' : 'Choose Logo'}
                      </button>
                      {formData.logoUrl && (
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => { setFormData(prev => ({ ...prev, logoUrl: '' })); setLogoPreview(null); }}
                        >
                          Remove
                        </button>
                      )}
                    </div>
                    <input
                      ref={fileInputRef}
                      type="file"
                      accept="image/*"
                      style={{ display: 'none' }}
                      onChange={handleLogoSelect}
                    />
                    <small style={{ color: '#64748b' }}>Square PNG, 64×64px or 128×128px recommended.</small>
                  </div>
                </>
              )}

              <div className="form-group">
                <label>Brand Name *</label>
                <input
                  type="text"
                  value={formData.brandName}
                  onChange={(e) => setFormData({ ...formData, brandName: e.target.value })}
                  placeholder="e.g., Acme Corp"
                  required
                />
                <small style={{ color: '#64748b' }}>The primary brand name used for sentiment analysis</small>
              </div>

              <div className="form-group">
                <label>Company Name *</label>
                <input
                  type="text"
                  value={formData.companyName}
                  onChange={(e) => setFormData({ ...formData, companyName: e.target.value })}
                  placeholder="e.g., Acme Corporation"
                  required
                />
                <small style={{ color: '#64748b' }}>The official company name</small>
              </div>

              <div className="form-group">
                <label>Brand Aliases</label>
                <div style={{ display: 'flex', gap: '0.5rem', marginBottom: '0.5rem' }}>
                  <input
                    type="text"
                    value={newAlias}
                    onChange={(e) => setNewAlias(e.target.value)}
                    placeholder="Add an alias..."
                    onKeyPress={(e) => { if (e.key === 'Enter') { e.preventDefault(); handleAddAlias(); } }}
                  />
                  <button type="button" className="btn btn-secondary" onClick={handleAddAlias}>Add</button>
                </div>
                <small style={{ color: '#64748b' }}>Alternative names or abbreviations (e.g., "ACME", "Acme Inc")</small>
                {formData.aliases.length > 0 && (
                  <div className="chip-list">
                    {formData.aliases.map((alias, index) => (
                      <div key={index} className="chip">
                        {alias}
                        <button type="button" className="chip-remove" onClick={() => handleRemoveAlias(index)} aria-label="Remove alias">×</button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="form-actions">
                {config && (
                  <button type="button" className="btn btn-secondary" onClick={handleCancel}>Cancel</button>
                )}
                <button type="submit" className="btn btn-primary">Save Configuration</button>
              </div>
            </form>
          </>
        ) : config ? (
          <>
            <h2>Current Brand Configuration</h2>
            <div style={{ display: 'grid', gap: '1.5rem' }}>
              <div>
                <div className="stat-label">App Title</div>
                <div className="stat-value" style={{ fontSize: '1.25rem' }}>{config.appTitle || 'Hospitality Insights (default)'}</div>
              </div>

              <div>
                <div className="stat-label">App Logo</div>
                <img
                  src={displayLogoSrc}
                  alt="Current logo"
                  style={{ height: '48px', width: '48px', objectFit: 'contain', marginTop: '0.5rem', background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', borderRadius: '6px', padding: '6px' }}
                />
                {!config.logoUrl && <div style={{ color: '#94a3b8', fontSize: '0.875rem', marginTop: '0.25rem' }}>Using default logo</div>}
              </div>

              <div>
                <div className="stat-label">Brand Name</div>
                <div className="stat-value" style={{ fontSize: '1.25rem' }}>{config.brandName}</div>
              </div>

              <div>
                <div className="stat-label">Company Name</div>
                <div className="stat-value" style={{ fontSize: '1.25rem' }}>{config.companyName}</div>
              </div>

              <div>
                <div className="stat-label">Brand Aliases ({config.aliases.length})</div>
                {config.aliases.length > 0 ? (
                  <div className="chip-list">
                    {config.aliases.map((alias, index) => (
                      <div key={index} className="chip">{alias}</div>
                    ))}
                  </div>
                ) : (
                  <div style={{ color: '#94a3b8', marginTop: '0.5rem' }}>No aliases configured</div>
                )}
              </div>

              {config.updatedAt && (
                <div>
                  <div className="stat-label">Last Updated</div>
                  <div style={{ color: '#64748b', marginTop: '0.5rem' }}>{new Date(config.updatedAt).toLocaleString()}</div>
                </div>
              )}
            </div>
          </>
        ) : (
          <div className="no-data">No brand configuration found. Please create one.</div>
        )}
      </div>
    </div>
  );
}
