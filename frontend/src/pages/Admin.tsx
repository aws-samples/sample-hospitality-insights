import { useState } from 'react';
import { SourceManagement } from '../components/Admin/SourceManagement';
import { KeywordManagement } from '../components/Admin/KeywordManagement';
import { CredentialManagement } from '../components/Admin/CredentialManagement';
import { AlertConfig } from '../components/Admin/AlertConfig';
import { PlatformConfig } from '../components/Admin/PlatformConfig';
import { BrandConfig } from '../components/Admin/BrandConfig';
import { DemoMode } from '../components/Admin/DemoMode';
import { BrandsPeople } from './Admin/BrandsPeople';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import '../components/Admin/Admin.css';

type AdminTab = 'sources' | 'keywords' | 'credentials' | 'alerts' | 'platforms' | 'brand' | 'brands-people' | 'demo';

export function Admin() {
  const [activeTab, setActiveTab] = useState<AdminTab>('sources');

  return (
    <div className="admin-container">
      <div className="admin-header">
        <h1>Administration <InfoPanel title="Administration" description={"Administration is where you configure everything that powers the monitoring system. Only users with the Admin role have access to this page.\nSocial Media Sources: Add and manage the Twitter accounts, Reddit subreddits, and TripAdvisor locations you want to monitor. Each source needs a platform type and identifier. The scraper runs on a schedule (configured via EventBridge) and pulls new posts from these sources.\nKeywords & Hashtags: Define the keywords and hashtags to track across all platforms. Posts matching these terms are flagged in the analysis pipeline and appear in keyword rankings and trend charts.\nAPI Credentials: Manage the API keys and secrets needed to access social media platforms (e.g., Reddit API credentials, ScrapingBee API key for TripAdvisor). Credentials are stored securely in AWS Secrets Manager and never exposed in logs or API responses.\nAlert Configuration: Set the sensitivity thresholds for automated alerts — including the time window for analysis, minimum post count before alerting, and the negative sentiment percentages that trigger High, Medium, and Low severity alerts.\nPlatform Status: View the current status of each platform's scraping pipeline — whether it's active, when it last ran, and any errors.\nBrand Settings: Configure your brand name and display settings used across the application.\nProperties & People: Manage your properties (hotel brands, locations) and the team members assigned to each. These are used when creating operations tasks — the chatbot and insights system reference this list for task assignment.\nDemo Mode: Toggle between live data and scrubbed demo data. When demo mode is active, the dashboard and analytics pages read from anonymized tables instead of production data."} /></h1>
        <p>Configure social media sources, keywords, and alert settings</p>
      </div>

      <div className="admin-tabs">
        <button
          className={activeTab === 'sources' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('sources')}
        >
          Social Media Sources
        </button>
        <button
          className={activeTab === 'keywords' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('keywords')}
        >
          Keywords & Hashtags
        </button>
        <button
          className={activeTab === 'credentials' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('credentials')}
        >
          API Credentials
        </button>
        <button
          className={activeTab === 'alerts' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('alerts')}
        >
          Alert Configuration
        </button>
        <button
          className={activeTab === 'platforms' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('platforms')}
        >
          Platform Status
        </button>
        <button
          className={activeTab === 'brand' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('brand')}
        >
          Brand Settings
        </button>
        <button
          className={activeTab === 'brands-people' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('brands-people')}
        >
          Properties & People
        </button>
        <button
          className={activeTab === 'demo' ? 'tab-button active' : 'tab-button'}
          onClick={() => setActiveTab('demo')}
        >
          Demo Mode
        </button>
      </div>

      <div className="admin-content">
        {activeTab === 'sources' && <SourceManagement />}
        {activeTab === 'keywords' && <KeywordManagement />}
        {activeTab === 'credentials' && <CredentialManagement />}
        {activeTab === 'alerts' && <AlertConfig />}
        {activeTab === 'platforms' && <PlatformConfig />}
        {activeTab === 'brand' && <BrandConfig />}
        {activeTab === 'brands-people' && <BrandsPeople />}
        {activeTab === 'demo' && <DemoMode />}
      </div>
    </div>
  );
}
