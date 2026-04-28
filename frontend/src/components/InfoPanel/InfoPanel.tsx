import { useState } from 'react';
import { createPortal } from 'react-dom';
import './InfoPanel.css';

interface InfoPanelProps {
  title: string;
  description: string;
}

export function InfoPanel({ title, description }: InfoPanelProps) {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <>
      <button
        className="info-panel-trigger"
        onClick={() => setIsOpen(true)}
        aria-label={`About ${title}`}
      >
        <svg viewBox="0 0 24 24" width="14" height="14" fill="currentColor" style={{ display: 'block' }}>
          <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10 10 10 10-4.48 10-10S17.52 2 12 2zm1 15h-2v-6h2v6zm0-8h-2V7h2v2z"/>
        </svg>
      </button>

      {isOpen && createPortal(
        <div className="info-panel-overlay" onClick={() => setIsOpen(false)}>
          <div className="info-panel-drawer" onClick={e => e.stopPropagation()}>
            <div className="info-panel-header">
              <span>{title}</span>
              <button onClick={() => setIsOpen(false)} aria-label="Close info panel">✕</button>
            </div>
            <div className="info-panel-body">
              {description.split('\n').map((line, i) => (
                <p key={i}>{line}</p>
              ))}
            </div>
          </div>
        </div>,
        document.body
      )}
    </>
  );
}
