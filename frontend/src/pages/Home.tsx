import { Link, useLocation } from 'react-router-dom';
import logo from '../assets/images/logo.png';
import logoBlack from '../assets/images/logo-black.png';
import bedrockLogo from '../assets/images/bedrock.png';
import archApiGateway from '../assets/images/arch_apigateway.png';
import archBedrock from '../assets/images/arch_bedrock.png';
import archCloudFront from '../assets/images/arch_cloudfront.png';
import archCognito from '../assets/images/arch_cognito.png';
import archComprehend from '../assets/images/arch_comprehend.png';
import archDynamoDB from '../assets/images/arch_dynamodb.png';
import archEventBridge from '../assets/images/arch_eventbridge.png';
import archLambda from '../assets/images/arch_lambda.png';
import archSecretsManager from '../assets/images/arch_secretsmanager.png';
import archStepFunctions from '../assets/images/arch_stepfunctions.png';
import './Home.css';

export function Home() {
  const location = useLocation();
  const isLoggedIn = location.pathname === '/about';

  return (
    <div className="home-page">
      {/* Navigation Bar - only show on public landing page */}
      {!isLoggedIn && (
        <nav className="home-navbar">
          <div className="home-nav-container">
            <a href="/" className="home-nav-brand">
              <img src={logoBlack} alt="Hospitality Insights Logo" className="home-nav-logo" />
              <h2>Hospitality Insights</h2>
            </a>
            <div className="home-nav-actions">
              <a href="/login" className="login-link">Sign In</a>
            </div>
          </div>
        </nav>
      )}

      {/* Hero Section */}
      <section className={`hero-section ${isLoggedIn ? 'logged-in' : ''}`}>
        <div className="hero-overlay">
          <div className="hero-content">
            <h1 className="hero-title">Transform Guest Feedback into Actionable Insights</h1>
            <p className="hero-subtitle">
              Real-time social media monitoring and sentiment analysis for hospitality brands, powered by Amazon Bedrock
            </p>
            <img src={bedrockLogo} alt="Amazon Bedrock" className="hero-bedrock-logo" />
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="features-section">
        <div className="container">
          <h2 className="section-title">Powerful Features for Modern Hospitality</h2>
          <p className="section-subtitle">
            Stay ahead of guest concerns and capitalize on positive sentiment with AI-powered monitoring
          </p>

          <div className="features-grid">
            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
                </svg>
              </div>
              <h3>Real-Time Monitoring</h3>
              <p>
                Track mentions across social media in real-time. Never miss a guest
                comment or service issue with automated scraping intervals.
              </p>
            </div>

            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
                  <circle cx="12" cy="7" r="4" />
                </svg>
              </div>
              <h3>AI-Powered Sentiment Analysis</h3>
              <p>
                Understand guest emotions with AI. Automatically
                classify feedback as positive, negative, or neutral with 95%+ accuracy.
              </p>
            </div>

            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                  <line x1="12" y1="9" x2="12" y2="13" />
                  <line x1="12" y1="17" x2="12.01" y2="17" />
                </svg>
              </div>
              <h3>Intelligent Alerts</h3>
              <p>
                Get notified instantly when issues arise. Smart thresholds detect outages, service
                problems, and negative sentiment spikes before they escalate.
              </p>
            </div>

            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
                  <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
                  <line x1="12" y1="22.08" x2="12" y2="12" />
                </svg>
              </div>
              <h3>Issue Classification</h3>
              <p>
                Automatically categorize posts as outages, service issues, or general feedback. 
                Filter out spam and inappropriate content to focus on what matters.
              </p>
            </div>

            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <line x1="12" y1="1" x2="12" y2="23" />
                  <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
                </svg>
              </div>
              <h3>Keyword Tracking</h3>
              <p>
                Monitor brand-specific keywords and hashtags. Track competitor mentions, 
                promotional campaigns, and trending topics relevant to your properties.
              </p>
            </div>

            <div className="feature-card">
              <div className="feature-icon">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <path d="M3 3v18h18" />
                  <path d="M18.7 8l-5.1 5.2-2.8-2.7L7 14.3" />
                </svg>
              </div>
              <h3>Historical Trends</h3>
              <p>
                Analyze sentiment patterns over time. Identify seasonal trends, measure campaign 
                effectiveness, and track brand reputation improvements.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Serverless Section */}
      <section className="serverless-section">
        <div className="container">
          <div className="serverless-badge">
            <h3>🚀 100% Serverless Architecture</h3>
            <p>
              Built entirely on AWS serverless services, Hospitality Insights automatically scales 
              with your properties and teams. No infrastructure to manage, no servers to maintain. 
              Pay only for what you use as your monitoring needs grow.
            </p>
            
            <div className="architecture-icons">
              <img src={archLambda} alt="AWS Lambda" />
              <img src={archApiGateway} alt="API Gateway" />
              <img src={archDynamoDB} alt="DynamoDB" />
              <img src={archBedrock} alt="Amazon Bedrock" />
              <img src={archStepFunctions} alt="Step Functions" />
              <img src={archEventBridge} alt="EventBridge" />
              <img src={archComprehend} alt="Amazon Comprehend" />
              <img src={archCognito} alt="Amazon Cognito" />
              <img src={archCloudFront} alt="CloudFront" />
              <img src={archSecretsManager} alt="Secrets Manager" />
            </div>
          </div>
        </div>
      </section>

      {/* Use Cases Section */}
      <section className="use-cases-section">
        <div className="container">
          <h2 className="section-title">Built for Hospitality Excellence</h2>
          
          <div className="use-cases-grid">
            <div className="use-case">
              <h3>🏨 Hotel Chains</h3>
              <p>
                Monitor guest satisfaction across multiple properties. Identify service gaps, 
                track amenity feedback, and respond to issues before they impact reviews.
              </p>
            </div>

            <div className="use-case">
              <h3>🍽️ Restaurant Groups</h3>
              <p>
                Track food quality mentions, service complaints, and dining experiences. 
                Catch health concerns early and celebrate positive culinary feedback.
              </p>
            </div>

            <div className="use-case">
              <h3>✈️ Travel Brands</h3>
              <p>
                Monitor booking experiences, travel disruptions, and customer service interactions. 
                Detect outages and respond to frustrated travelers in real-time.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Stats Section */}
      <section className="stats-section">
        <div className="container">
          <div className="stats-grid">
            <div className="stat">
              <div className="stat-number">15min</div>
              <div className="stat-label">Monitoring Interval</div>
            </div>
            <div className="stat">
              <div className="stat-number">24/7</div>
              <div className="stat-label">Automated Tracking</div>
            </div>
            <div className="stat">
              <div className="stat-number">AI</div>
              <div className="stat-label">Powered Analysis</div>
            </div>
          </div>
        </div>
      </section>

      {/* CTA Section */}
      <section className="cta-section">
        <div className="container">
          <h2>Ready to Transform Your Guest Intelligence?</h2>
          <p>Start monitoring social sentiment and turn feedback into action</p>
          <Link to="/login" className="cta-button-secondary">
            Get Started
          </Link>
        </div>
      </section>
    </div>
  );
}
