import { useEffect, useState } from 'react';
import { fetchAlerts, resolveAlert, acknowledgeAlert, deleteAlert } from '../services/api';
import { AlertList } from '../components/Alerts/AlertList';
import { AlertModal } from '../components/Alerts/AlertModal';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import type { Alert } from '../types';
import '../components/Alerts/Alerts.css';

export function Alerts() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [selectedAlert, setSelectedAlert] = useState<Alert | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [updatingAlertId, setUpdatingAlertId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('new');

  const loadAlerts = async (status: string = 'new') => {
    setLoading(true);
    setError(null);
    
    try {
      // Fetch alerts with the specified status filter
      const data = await fetchAlerts(undefined, undefined, undefined, undefined, status);
      setAlerts(data);
    } catch (err: any) {
      console.error('Failed to load alerts:', err);
      setError(err?.message || 'Failed to load alerts');
    } finally {
      setLoading(false);
    }
  };

  const handleStatusFilterChange = (status: string) => {
    setStatusFilter(status);
    loadAlerts(status);
  };

  const handleResolveAlert = async (alertId: string) => {
    setUpdatingAlertId(alertId);
    
    try {
      await resolveAlert(alertId);
      
      // Update the alert status in the list
      setAlerts(alerts.map(a => 
        a.alertId === alertId ? { ...a, status: 'resolved' } : a
      ));
      
      // Update selected alert if it's the one being resolved
      if (selectedAlert?.alertId === alertId) {
        setSelectedAlert({ ...selectedAlert, status: 'resolved' });
      }
    } catch (err: any) {
      console.error('Failed to resolve alert:', err);
      setError(err?.message || 'Failed to resolve alert');
    } finally {
      setUpdatingAlertId(null);
    }
  };

  const handleAcknowledgeAlert = async (alertId: string) => {
    setUpdatingAlertId(alertId);
    
    try {
      await acknowledgeAlert(alertId);
      
      // Update the alert status in the list
      setAlerts(alerts.map(a => 
        a.alertId === alertId ? { ...a, status: 'acknowledged' } : a
      ));
      
      // Update selected alert if it's the one being acknowledged
      if (selectedAlert?.alertId === alertId) {
        setSelectedAlert({ ...selectedAlert, status: 'acknowledged' });
      }
    } catch (err: any) {
      console.error('Failed to acknowledge alert:', err);
      setError(err?.message || 'Failed to acknowledge alert');
    } finally {
      setUpdatingAlertId(null);
    }
  };

  const handleDeleteAlert = async (alertId: string) => {
    if (!confirm('Are you sure you want to permanently delete this alert?')) {
      return;
    }
    
    setUpdatingAlertId(alertId);
    
    try {
      await deleteAlert(alertId);
      
      // Remove the alert from the list
      setAlerts(alerts.filter(a => a.alertId !== alertId));
      
      // Close details if this alert was selected
      if (selectedAlert?.alertId === alertId) {
        setSelectedAlert(null);
      }
    } catch (err: any) {
      console.error('Failed to delete alert:', err);
      setError(err?.message || 'Failed to delete alert');
    } finally {
      setUpdatingAlertId(null);
    }
  };

  useEffect(() => {
    loadAlerts(statusFilter);
  }, []);

  if (loading) {
    return (
      <div className="alerts-container">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading alerts...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="alerts-container">
        <div className="error-message">
          <strong>Error:</strong> {error}
        </div>
        <button onClick={() => loadAlerts(statusFilter)} className="btn-primary">
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="alerts-container">
      <div className="alerts-header">
        <h1>Alerts <InfoPanel title="Alerts" description={"Alerts are triggered automatically when negative sentiment spikes above configured thresholds on any monitored platform. The system checks for significant increases compared to a historical baseline and deduplicates alerts — a maximum of one alert per hour for the same issue type on the same platform.\nEach alert includes the platform, issue type, severity level (High, Medium, or Low), sentiment metrics comparing the current window to the baseline, and sample posts that contributed to the spike.\nSeverity levels: High means 50% or more of posts are negative, Medium is 30-50%, and Low is below 30%.\nYou can filter alerts by status: New (unreviewed), Acknowledged (seen but not resolved), or Resolved. Click any alert to see full details including the sentiment breakdown and sample posts.\nOutage-type alerts are routed to a dedicated SNS topic for faster response. All other alerts go to the general alerts topic.\nTo adjust alert sensitivity, go to Administration > Alert Configuration where you can set the time window, minimum post threshold, and severity thresholds."} /></h1>
        <button onClick={() => loadAlerts(statusFilter)} className="btn-secondary">
          Refresh
        </button>
      </div>

      <AlertList
        alerts={alerts}
        selectedAlert={selectedAlert}
        onAlertSelect={setSelectedAlert}
        statusFilter={statusFilter}
        onStatusFilterChange={handleStatusFilterChange}
      />

      {selectedAlert && (
        <AlertModal
          alert={selectedAlert}
          onClose={() => setSelectedAlert(null)}
          onResolve={handleResolveAlert}
          onAcknowledge={handleAcknowledgeAlert}
          onDelete={handleDeleteAlert}
          isUpdating={updatingAlertId === selectedAlert.alertId}
        />
      )}
    </div>
  );
}
