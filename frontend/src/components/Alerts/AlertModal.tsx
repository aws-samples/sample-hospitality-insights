import { useEffect } from 'react';
import { useEffect } from 'react';
import { AlertDetails } from './AlertDetails';
import type { Alert } from '../../types';
import './AlertModal.css';

interface AlertModalProps {
  alert: Alert;
  onClose: () => void;
  onResolve: (alertId: string) => void;
  onAcknowledge: (alertId: string) => void;
  onDelete: (alertId: string) => void;
  isUpdating: boolean;
}

export function AlertModal({ alert, onClose, onResolve, onAcknowledge, onDelete, isUpdating }: AlertModalProps) {
  // Close on Escape
  useEffect(() => {
    const handler = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose(); };
    document.addEventListener('keydown', handler);
    return () => document.removeEventListener('keydown', handler);
  }, [onClose]);

  return (
    <div className="alert-modal-overlay" onClick={onClose}>
      <div className="alert-modal-content" onClick={e => e.stopPropagation()}>
        <AlertDetails
          alert={alert}
          onClose={onClose}
          onResolve={onResolve}
          onAcknowledge={onAcknowledge}
          onDelete={onDelete}
          isUpdating={isUpdating}
        />
      </div>
    </div>
  );
}
