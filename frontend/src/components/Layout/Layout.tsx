import { ReactNode, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChatWidget } from '../ChatWidget/ChatWidget';
import logo from '../../assets/images/logo.png';
import './Layout.css';

interface LayoutProps {
  children: ReactNode;
  user?: { username: string; role: string };
  onLogout?: () => void;
  appTitle?: string;
  logoUrl?: string;
  onBrandConfigSaved?: () => void;
}

export function Layout({ children, user, onLogout, appTitle, logoUrl }: LayoutProps) {
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleSignOut = () => {
    if (onLogout) onLogout();
  };

  const toggleMobileMenu = () => setMobileMenuOpen(!mobileMenuOpen);
  const closeMobileMenu = () => setMobileMenuOpen(false);

  const displayTitle = appTitle || 'Hospitality Insights';
  const displayLogo = logoUrl || logo;

  return (
    <div className="layout">
      <nav className="navbar">
        <Link to="/" className="navbar-brand">
          <img src={displayLogo} alt={`${displayTitle} Logo`} className="navbar-logo" />
          <h1>{displayTitle}</h1>
        </Link>

        <button className={`hamburger-menu ${mobileMenuOpen ? 'is-open' : ''}`} onClick={toggleMobileMenu} aria-label="Toggle menu">
          <span></span>
          <span></span>
          <span></span>
        </button>

        <div className={`navbar-menu ${mobileMenuOpen ? 'mobile-open' : ''}`}>
          <Link to="/" className={location.pathname === '/' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Dashboard</Link>
          <Link to="/content-intelligence" className={location.pathname === '/content-intelligence' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Content Intelligence</Link>
          <Link to="/historical" className={location.pathname === '/historical' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Historical Trends</Link>
          <Link to="/insights" className={location.pathname === '/insights' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Insights</Link>
          <Link to="/actions" className={location.pathname === '/actions' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Operations</Link>
          <Link to="/alerts" className={location.pathname === '/alerts' ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Alerts</Link>
          {user?.role === 'Admin' || user?.role === 'PowerUser' ? (
            <Link to="/admin" className={location.pathname.startsWith('/admin') ? 'nav-link active' : 'nav-link'} onClick={closeMobileMenu}>Admin</Link>
          ) : null}
        </div>

        <div className="navbar-user">
          {user && (
            <>
              <span className="user-info">{user.username} ({user.role})</span>
              <button onClick={handleSignOut} className="btn-logout">Sign Out</button>
            </>
          )}
        </div>
      </nav>

      <main className="main-content">
        {children}
      </main>

      <ChatWidget />
    </div>
  );
}
