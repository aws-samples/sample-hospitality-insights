import { useState, useEffect } from 'react';
import { fetchTableConfig, updateTableConfig, triggerScrubRun, triggerScraperRun, type TableConfig } from '../../services/api';
import { useAdminGuard } from '../../hooks/useAdminGuard';

export function DemoMode() {
  const [config, setConfig] = useState<TableConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [scrubbing, setScrubbing] = useState(false);
  const [scrubResult, setScrubResult] = useState<string | null>(null);
  const [scrapingRunning, setScrapingRunning] = useState(false);
  const [scraperResult, setScraperResult] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const requireAdmin = useAdminGuard(setError);

  useEffect(() => {
    fetchTableConfig()
      .then(setConfig)
      .catch(e => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  async function handleToggle() {
    if (!requireAdmin()) return;
    if (!config) return;
    setSaving(true);
    setError(null);
    try {
      const updated = await updateTableConfig({ demoMode: !config.demoMode });
      setConfig(updated);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setSaving(false);
    }
  }

  async function handleScrubRun() {
    if (!requireAdmin()) return;
    setScrubbing(true);
    setScrubResult(null);
    setError(null);
    try {
      const result = await triggerScrubRun();
      setScrubResult(`Scrub run started. Execution: ${result.executionArn.split(':').pop()}`);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setScrubbing(false);
    }
  }

  async function handleScraperRun() {
    if (!requireAdmin()) return;
    setScrapingRunning(true);
    setScraperResult(null);
    setError(null);
    try {
      const result = await triggerScraperRun();
      setScraperResult(`Scraper run started. Execution: ${result.executionArn.split(':').pop()}`);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setScrapingRunning(false);
    }
  }

  if (loading) return <div className="loading">Loading configuration...</div>;

  return (
    <div className="demo-mode-container">
      <h2>Demo Mode</h2>
      <p className="demo-mode-description">
        When demo mode is enabled, the dashboard reads from scrubbed tables with anonymized hotel names.
        Disable to show live data.
      </p>

      {error && <div className="error-message">{error}</div>}
      {scrubResult && <div className="success">{scrubResult}</div>}
      {scraperResult && <div className="success">{scraperResult}</div>}

      <div className="demo-mode-toggle-row">
        <div className="demo-mode-status">
          <span className={`status-badge ${config?.demoMode ? 'status-demo' : 'status-live'}`}>
            {config?.demoMode ? 'Demo Mode' : 'Live Mode'}
          </span>
          <span className="status-label">
            {config?.demoMode ? 'Showing anonymized data' : 'Showing live data'}
          </span>
        </div>
        <label className="toggle-switch">
          <input
            type="checkbox"
            checked={config?.demoMode ?? false}
            onChange={handleToggle}
            disabled={saving}
          />
          <span className="toggle-slider"></span>
        </label>
      </div>

      <div className="demo-mode-tables">
        <h3>Active Tables</h3>
        <table className="config-table">
          <thead>
            <tr>
              <th>Data Type</th>
              <th>Active Table</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td>Analysis Results</td>
              <td><code>{config?.analysisResultsTable ?? '—'}</code></td>
            </tr>
            <tr>
              <td>Insights</td>
              <td><code>{config?.insightsTable ?? '—'}</code></td>
            </tr>
          </tbody>
        </table>
      </div>

      <div className="demo-mode-scrub">
        <h3>Scrub Data</h3>
        <p className="demo-mode-description">
          Run the data transform pipeline to re-scrub live data into the demo tables.
          This may take several minutes.
        </p>
        <button
          className="btn-primary"
          onClick={handleScrubRun}
          disabled={scrubbing}
        >
          {scrubbing ? 'Starting...' : 'Run Scrub Pipeline'}
        </button>
      </div>

      <div className="demo-mode-scrub">
        <h3>Run Scrapers</h3>
        <p className="demo-mode-description">
          Manually trigger the scraper workflow to fetch new posts from all enabled sources.
        </p>
        <button
          className="btn-primary"
          onClick={handleScraperRun}
          disabled={scrapingRunning}
        >
          {scrapingRunning ? 'Starting...' : 'Run Scraper Workflow'}
        </button>
      </div>
    </div>
  );
}
