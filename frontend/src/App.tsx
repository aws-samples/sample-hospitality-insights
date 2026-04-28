import { useState, useEffect, useCallback } from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { LoginForm } from './components/Auth/LoginForm';
import { OAuthCallback } from './components/Auth/OAuthCallback';
import { Layout } from './components/Layout/Layout';
import { Home } from './pages/Home';
import { Dashboard } from './pages/Dashboard';
import { HistoricalTrends } from './pages/HistoricalTrends';
import { ContentIntelligence } from './pages/ContentIntelligence';
import { Alerts } from './pages/Alerts';
import { Insights } from './components/Insights/Insights';
import { Actions } from './pages/Actions';
import { Admin } from './pages/Admin';
import { getUserEmail, getUserRole, clearAuthTokens, fetchBrandConfig } from './services/api';
import './App.css';

interface User {
  username: string;
  role: string;
}

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [appTitle, setAppTitle] = useState('');
  const [logoUrl, setLogoUrl] = useState('');

  const loadBrandConfig = useCallback(async () => {
    try {
      const config = await fetchBrandConfig();
      setAppTitle(config.appTitle || '');
      setLogoUrl(config.logoUrl || '');
    } catch {
      // silently fall back to defaults
    }
  }, []);

  useEffect(() => {
    const email = getUserEmail();
    if (email) {
      setUser({ username: email, role: getUserRole() });
      loadBrandConfig();
    }
    setIsLoading(false);
  }, [loadBrandConfig]);

  function handleLoginSuccess() {
    const email = getUserEmail() || 'User';
    setUser({ username: email, role: getUserRole() });
    loadBrandConfig();
  }

  function handleLogout() {
    clearAuthTokens();
    setUser(null);
    setAppTitle('');
    setLogoUrl('');
  }

  if (isLoading) {
    return <div>Loading...</div>;
  }

  if (!user) {
    return (
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<LoginForm onSuccess={handleLoginSuccess} />} />
          <Route path="/callback" element={<OAuthCallback onSuccess={handleLoginSuccess} />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </BrowserRouter>
    );
  }

  return (
    <BrowserRouter>
      <Layout user={user} onLogout={handleLogout} appTitle={appTitle} logoUrl={logoUrl} onBrandConfigSaved={loadBrandConfig}>
        <Routes>
          <Route path="/about" element={<Navigate to="/" replace />} />
          <Route path="/" element={<Dashboard />} />
          <Route path="/historical" element={<HistoricalTrends />} />
          <Route path="/content-intelligence" element={<ContentIntelligence />} />
          <Route path="/alerts" element={<Alerts />} />
          <Route path="/insights" element={<Insights />} />
          <Route path="/actions" element={<Actions />} />
          <Route path="/admin" element={user.role === 'Admin' || user.role === 'PowerUser' ? <Admin /> : <Navigate to="/" replace />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

export default App;
