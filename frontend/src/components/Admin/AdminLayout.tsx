import { useState, useEffect } from 'react';
import { SourceManagement } from './SourceManagement';
import { CredentialManagement } from './CredentialManagement';
import { KeywordManagement } from './KeywordManagement';
import { BrandConfig } from './BrandConfig';
import { AlertConfig } from './AlertConfig';
import { PlatformConfig } from './PlatformConfig';
import './Admin.css';

type AdminSection = 'sources' | 'credentials' | 'keywords' | 'brand' | 'alerts' | 'platforms';

interface AdminLayoutProps {
  userRole?: string;
}

export function AdminLayout({ userRole }: AdminLayoutProps) {
  const [activeSection, setActiveSection] = useState<AdminSection>('sources');
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    // Check if user has admin role
    setIsAdmin(userRole === 'Admin');
  }, [userRole]);

  if (!isAdmin) {
    return (
      <div className="admin-container">
        <div className="admin-card">
          <div className="error">
            <h2>Access Denied</h2>
            <p>You must be an administrator to access this section.</p>
          </div>
        </div>
      </div>
    );
  }

  const renderSection = () => {
    switch (activeSection) {
      case 'sources':
        return <SourceManagement />;
      case 'credentials':
        return <CredentialManagement />;
      case 'keywords':
        return <KeywordManagement />;
      case 'brand':
        return <BrandConfig />;
      case 'alerts':
        return <AlertConfig />;
      case 'platforms':
        return <PlatformConfig />;
      default:
        return <SourceManagement />;
    }
  };

  return (
    <div className="sidebar-layout">
      {/* Sidebar Navigation */}
      <div className="sidebar">
        <div className="sidebar-header">
          <h2 className="sidebar-title">Admin Panel</h2>
        </div>

        <nav>
          <button
            className={`admin-nav-item ${activeSection === 'sources' ? 'active' : ''}`}
            onClick={() => setActiveSection('sources')}
          >
            <span className="nav-icon">🔗</span>
            Source Management
          </button>

          <button
            className={`admin-nav-item ${activeSection === 'credentials' ? 'active' : ''}`}
            onClick={() => setActiveSection('credentials')}
          >
            <span className="nav-icon">🔐</span>
            Credentials
          </button>

          <button
            className={`admin-nav-item ${activeSection === 'keywords' ? 'active' : ''}`}
            onClick={() => setActiveSection('keywords')}
          >
            <span className="nav-icon">🏷️</span>
            Keywords & Hashtags
          </button>

          <button
            className={`admin-nav-item ${activeSection === 'brand' ? 'active' : ''}`}
            onClick={() => setActiveSection('brand')}
          >
            <span className="nav-icon">🏢</span>
            Brand Configuration
          </button>

          <button
            className={`admin-nav-item ${activeSection === 'alerts' ? 'active' : ''}`}
            onClick={() => setActiveSection('alerts')}
          >
            <span className="nav-icon">🔔</span>
            Alert Configuration
          </button>

          <button
            className={`admin-nav-item ${activeSection === 'platforms' ? 'active' : ''}`}
            onClick={() => setActiveSection('platforms')}
          >
            <span className="nav-icon">📊</span>
            Platform Status
          </button>
        </nav>
      </div>

      {/* Main Content */}
      <div className="main-content-area">
        {renderSection()}
      </div>
    </div>
  );
}
