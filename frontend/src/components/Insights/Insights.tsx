import { useState, useEffect } from 'react';
import { generateInsights, fetchInsightDetails, listInsights, createAction, listBrands, listPeople, type Brand, type Person } from '../../services/api';
import type { InsightSummary, InsightDetails } from '../../types';
import { InfoPanel } from '../InfoPanel/InfoPanel';
import './Insights.css';

export function Insights() {
  const [startDate, setStartDate] = useState('');
  const [endDate, setEndDate] = useState('');
  const [sentiment, setSentiment] = useState<string>('all');
  const [loading, setLoading] = useState(false);
  const [insightsList, setInsightsList] = useState<InsightSummary[]>([]);
  const [listSentimentFilter, setListSentimentFilter] = useState<string>('all');
  const [selectedInsight, setSelectedInsight] = useState<InsightDetails | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const [hasMore, setHasMore] = useState(false);
  const [nextKey, setNextKey] = useState<string | undefined>(undefined);
  const [pageKeys, setPageKeys] = useState<(string | undefined)[]>([undefined]); // Track keys for each page
  const [totalCount, setTotalCount] = useState<number | undefined>(undefined);
  const [showActionModal, setShowActionModal] = useState(false);
  const [actionForm, setActionForm] = useState({
    title: '',
    description: '',
    brandId: '',
    personId: '',
    dueDate: ''
  });
  const [creatingAction, setCreatingAction] = useState(false);
  const [brands, setBrands] = useState<Brand[]>([]);
  const [people, setPeople] = useState<Person[]>([]);
  const [filteredPeople, setFilteredPeople] = useState<Person[]>([]);
  const itemsPerPage = 10;

  // Load insights on mount
  useEffect(() => {
    loadInsights();
    loadBrandsAndPeople();
  }, []);

  // Reload when sentiment filter changes
  useEffect(() => {
    setCurrentPage(1);
    setPageKeys([undefined]);
    loadInsights(undefined, listSentimentFilter);
  }, [listSentimentFilter]);

  // Filter people when brand changes
  useEffect(() => {
    if (actionForm.brandId) {
      const filtered = people.filter(p => p.brandId === actionForm.brandId);
      setFilteredPeople(filtered);
      // Reset person selection if current person is not in the filtered list
      if (actionForm.personId && !filtered.find(p => p.personId === actionForm.personId)) {
        setActionForm(prev => ({ ...prev, personId: '' }));
      }
    } else {
      setFilteredPeople([]);
      setActionForm(prev => ({ ...prev, personId: '' }));
    }
  }, [actionForm.brandId, people]);

  const loadBrandsAndPeople = async () => {
    try {
      const [brandsData, peopleData] = await Promise.all([
        listBrands(),
        listPeople()
      ]);
      setBrands(brandsData);
      setPeople(peopleData);
    } catch (err) {
      console.error('Failed to load brands and people:', err);
    }
  };

  const loadInsights = async (pageKey?: string, sentiment?: string) => {
    try {
      setLoading(true);
      const sentimentFilter = sentiment !== undefined ? sentiment : listSentimentFilter;
      const result = await listInsights(itemsPerPage, pageKey, sentimentFilter);
      setInsightsList(result.insights);
      setHasMore(result.hasMore);
      setNextKey(result.nextKey);
      if (result.totalCount !== undefined) {
        setTotalCount(result.totalCount);
      }
      setLoading(false);
    } catch (err) {
      console.error('Failed to load insights:', err);
      setLoading(false);
    }
  };

  const goToNextPage = async () => {
    if (!hasMore || !nextKey) return;
    
    // Save the next key for this page
    const newPageKeys = [...pageKeys];
    newPageKeys[currentPage] = nextKey;
    setPageKeys(newPageKeys);
    
    setCurrentPage(currentPage + 1);
    await loadInsights(nextKey, listSentimentFilter);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const goToPreviousPage = async () => {
    if (currentPage === 1) return;
    
    const prevPage = currentPage - 1;
    const prevKey = pageKeys[prevPage - 1]; // Page 1 uses undefined, page 2 uses pageKeys[0], etc.
    
    setCurrentPage(prevPage);
    await loadInsights(prevKey, listSentimentFilter);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const handleGenerate = async () => {
    if (!startDate || !endDate) {
      setError('Please select both start and end dates');
      return;
    }

    const startTime = new Date(startDate).getTime();
    const endTime = new Date(endDate).getTime();

    if (startTime >= endTime) {
      setError('End date must be after start date');
      return;
    }

    setLoading(true);
    setError(null);

    try {
      await generateInsights(startTime, endTime, sentiment !== 'all' ? sentiment : undefined);
      
      // Wait a bit then reload the list
      setTimeout(() => {
        setCurrentPage(1);
        setPageKeys([undefined]);
        loadInsights();
      }, 5000);
    } catch (err) {
      setError('Failed to generate insights. Please try again.');
      setLoading(false);
    }
  };

  const handleSelectInsight = async (postId: string) => {
    try {
      const details = await fetchInsightDetails(postId);
      setSelectedInsight(details);
    } catch (err) {
      setError('Failed to load insight details');
    }
  };

  const formatDate = (timestamp: number) => {
    return new Date(timestamp).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric'
    });
  };

  const formatDateTime = (timestamp: number) => {
    return new Date(timestamp).toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const handleCreateAction = (recommendation: string) => {
    if (!selectedInsight) return;
    
    setActionForm({
      title: recommendation.substring(0, 100),
      description: recommendation,
      brandId: '',
      personId: '',
      dueDate: new Date(Date.now() + 7 * 24 * 60 * 60 * 1000).toISOString().split('T')[0] // Default 7 days from now
    });
    setShowActionModal(true);
  };

  const handleSubmitAction = async () => {
    if (!selectedInsight || !actionForm.title || !actionForm.dueDate) {
      setError('Please fill in all required fields');
      return;
    }

    setCreatingAction(true);
    try {
      // Get the person's name if a person is selected
      const selectedPerson = actionForm.personId 
        ? people.find(p => p.personId === actionForm.personId)
        : null;
      
      await createAction({
        title: actionForm.title,
        description: actionForm.description,
        assignedTo: selectedPerson ? selectedPerson.name : '',
        dueDate: new Date(actionForm.dueDate).getTime(),
        insightPostId: selectedInsight.postId,
        insightTopic: selectedInsight.topic
      });
      
      setShowActionModal(false);
      setActionForm({ title: '', description: '', brandId: '', personId: '', dueDate: '' });
      setError(null);
      alert('Action created successfully!');
    } catch (err: any) {
      setError(err.message || 'Failed to create action');
    } finally {
      setCreatingAction(false);
    }
  };

  return (
    <div className="insights-container">
      <div className="insights-header">
        <h1>Insights <InfoPanel title="Insights" description={"Insights uses Amazon Bedrock (Claude) to analyze individual social media posts and their comments, generating AI-powered summaries with actionable recommendations.\nTo generate new insights, select a date range and optionally filter by sentiment type, then click Generate Insights. The system finds posts with comments in that window, sends them to Bedrock for analysis, and stores the results. Generation can take a few minutes depending on volume.\nThe insights list shows all generated insights with their topic, sentiment, author, platform, and comment count. Use the sentiment filter to focus on positive, negative, or neutral insights. Click any insight to see the full details.\nEach insight includes the original post content, a topic summary, key insights extracted by the AI, and specific recommendations for action.\nThe lightning bolt icon next to each recommendation lets you instantly create an operations task from it. When creating a task, you can select a property and assign it to a specific team member — the property and people lists are managed in Administration > Properties & People.\nInsights are deduplicated by post ID, so regenerating for the same time range will update existing insights rather than creating duplicates.\nPosts are analyzed using AWS Comprehend for sentiment scoring and Amazon Bedrock Claude for topic extraction, insight generation, and recommendation creation."} /></h1>
        <p>Generate AI-powered insights from your social media data</p>
      </div>

      <div className="insights-generator">
        <div className="date-range-selector">
          <div className="date-input-group">
            <label htmlFor="start-date">Start Date</label>
            <input
              id="start-date"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              disabled={loading}
            />
          </div>
          
          <div className="date-input-group">
            <label htmlFor="end-date">End Date</label>
            <input
              id="end-date"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              disabled={loading}
            />
          </div>

          <div className="date-input-group">
            <label htmlFor="sentiment-filter">Sentiment Filter</label>
            <select
              id="sentiment-filter"
              value={sentiment}
              onChange={(e) => setSentiment(e.target.value)}
              disabled={loading}
              className="sentiment-select"
            >
              <option value="all">All Sentiments</option>
              <option value="positive">Positive Only</option>
              <option value="neutral">Neutral Only</option>
              <option value="negative">Negative Only</option>
            </select>
          </div>

          <button
            className="generate-button"
            onClick={handleGenerate}
            disabled={loading}
          >
            {loading ? 'Generating...' : 'Generate Insights'}
          </button>
        </div>

        {error && (
          <div className="error-message">
            {error}
          </div>
        )}

        {loading && (
          <div className="loading-indicator">
            <div className="spinner"></div>
            <p>Analyzing posts and generating insights... This may take a few minutes. The page will refresh automatically.</p>
          </div>
        )}
      </div>

      {selectedInsight ? (
        <div className="insight-details">
          <div className="details-actions">
            <button className="back-button" onClick={() => setSelectedInsight(null)}>
              ← Back to List
            </button>
            <button className="refresh-button" onClick={() => {
              setCurrentPage(1);
              setPageKeys([undefined]);
              loadInsights();
            }}>
              ↻ Refresh
            </button>
          </div>
          
          <div className="insight-card">
            <div className="insight-header">
              <div className="post-info">
                <span className="post-author">{selectedInsight.author}</span>
                <span className="post-platform">{selectedInsight.platform}</span>
                <span className="post-date">{formatDateTime(selectedInsight.timestamp)}</span>
                {selectedInsight.commentCount > 0 && (
                  <span className="comment-count">{selectedInsight.commentCount} comments</span>
                )}
              </div>
              <a 
                href={selectedInsight.url} 
                target="_blank" 
                rel="noopener noreferrer"
                className="view-post-link"
              >
                View Post →
              </a>
            </div>

            <div className="post-content">
              <p>{selectedInsight.content}</p>
            </div>

            <div className="insight-topic">
              <h4>Topic</h4>
              <p>{selectedInsight.topic}</p>
            </div>

            <div className="insight-section">
              <h4>Key Insights</h4>
              <ul className="insights-bullets">
                {selectedInsight.insights.map((item, i) => (
                  <li key={i}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="insight-section recommendations">
              <h4>Recommendations</h4>
              <ul className="recommendations-bullets">
                {selectedInsight.recommendations.map((item, i) => (
                  <li key={i}>
                    {item}
                    <button
                      className="create-action-button"
                      onClick={() => handleCreateAction(item)}
                      title="Create action from this recommendation"
                    >
                      <svg viewBox="0 0 24 24" fill="currentColor" className="lightning-icon">
                        <path d="M13 2L3 14h9l-1 8 10-12h-9l1-8z" />
                      </svg>
                    </button>
                  </li>
                ))}
              </ul>
            </div>

            <div className="insight-meta">
              <span>Generated: {formatDateTime(selectedInsight.generatedAt)}</span>
            </div>
          </div>
        </div>
      ) : (
        <div className="insights-list-view">
          <div className="list-header">
            <h3>Available Insights ({totalCount !== undefined ? totalCount : '...'})</h3>
            <div className="list-actions">
              <select
                value={listSentimentFilter}
                onChange={(e) => setListSentimentFilter(e.target.value)}
                className="sentiment-filter-select"
              >
                <option value="all">All Sentiments</option>
                <option value="positive">Positive</option>
                <option value="neutral">Neutral</option>
                <option value="negative">Negative</option>
              </select>
              <button className="refresh-button" onClick={() => {
                setCurrentPage(1);
                setPageKeys([undefined]);
                loadInsights();
              }}>
                ↻ Refresh
              </button>
            </div>
          </div>
          
          {insightsList.length === 0 ? (
            <div className="no-results">
              <p>
                {totalCount === 0
                  ? "No insights generated yet. Select a date range and click \"Generate Insights\" to get started."
                  : `No ${listSentimentFilter !== 'all' ? listSentimentFilter : ''} insights found. Try a different filter.`
                }
              </p>
            </div>
          ) : (
            <div className="insights-list">
              {insightsList.map((insight) => (
                <div 
                  key={insight.postId} 
                  className="insight-list-item"
                  onClick={() => handleSelectInsight(insight.postId)}
                >
                  <div className="insight-list-header">
                    <h4>{insight.topic}</h4>
                    <span className={`sentiment-badge ${insight.sentimentType}`}>
                      {insight.sentimentType}
                    </span>
                  </div>
                  
                  <p className="insight-preview">{insight.contentPreview}</p>
                  
                  <div className="insight-list-meta">
                    <span className="meta-item">{insight.author}</span>
                    <span className="meta-item">{insight.platform}</span>
                    <span className="meta-item">{formatDate(insight.timestamp)}</span>
                    <span className="meta-item">{insight.commentCount} comments</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {(currentPage > 1 || hasMore) && (
            <div className="pagination">
              <button 
                className="pagination-button"
                onClick={goToPreviousPage}
                disabled={currentPage === 1 || loading}
              >
                ← Previous
              </button>
              
              <div className="pagination-info">
                Page {currentPage} ({insightsList.length} items)
              </div>
              
              <button 
                className="pagination-button"
                onClick={goToNextPage}
                disabled={!hasMore || loading}
              >
                Next →
              </button>
            </div>
          )}
        </div>
      )}

      {/* Action Creation Modal */}
      {showActionModal && (
        <div className="modal-overlay" onClick={() => setShowActionModal(false)}>
          <div className="modal-content" onClick={(e) => e.stopPropagation()}>
            <div className="modal-header">
              <h3>Create Action</h3>
              <button className="modal-close" onClick={() => setShowActionModal(false)}>×</button>
            </div>
            
            <div className="modal-body">
              <div className="form-group">
                <label htmlFor="action-title">Title *</label>
                <input
                  id="action-title"
                  type="text"
                  value={actionForm.title}
                  onChange={(e) => setActionForm({ ...actionForm, title: e.target.value })}
                  placeholder="Action title"
                  maxLength={200}
                />
              </div>

              <div className="form-group">
                <label htmlFor="action-description">Description</label>
                <textarea
                  id="action-description"
                  value={actionForm.description}
                  onChange={(e) => setActionForm({ ...actionForm, description: e.target.value })}
                  placeholder="Action details"
                  rows={4}
                />
              </div>

              <div className="form-group">
                <label htmlFor="action-brand">Property</label>
                <select
                  id="action-brand"
                  value={actionForm.brandId}
                  onChange={(e) => setActionForm({ ...actionForm, brandId: e.target.value, personId: '' })}
                >
                  <option value="">Select a property (optional)</option>
                  {brands.map(brand => (
                    <option key={brand.brandId} value={brand.brandId}>
                      {brand.name}
                    </option>
                  ))}
                </select>
              </div>

              {actionForm.brandId && (
                <div className="form-group">
                  <label htmlFor="action-person">Assign To Person</label>
                  <select
                    id="action-person"
                    value={actionForm.personId}
                    onChange={(e) => setActionForm({ ...actionForm, personId: e.target.value })}
                  >
                    <option value="">Select a person (optional)</option>
                    {filteredPeople.map(person => (
                      <option key={person.personId} value={person.personId}>
                        {person.name} {person.role && `- ${person.role}`}
                      </option>
                    ))}
                  </select>
                  {filteredPeople.length === 0 && (
                    <small style={{ color: '#999', fontSize: '0.85rem', marginTop: '0.25rem', display: 'block' }}>
                      No people found for this property. Add people in Admin → Properties & People.
                    </small>
                  )}
                </div>
              )}

              <div className="form-group">
                <label htmlFor="action-due">Due Date *</label>
                <input
                  id="action-due"
                  type="date"
                  value={actionForm.dueDate}
                  onChange={(e) => setActionForm({ ...actionForm, dueDate: e.target.value })}
                />
              </div>

              {error && (
                <div className="error-message">
                  {error}
                </div>
              )}
            </div>

            <div className="modal-footer">
              <button
                className="btn-cancel"
                onClick={() => setShowActionModal(false)}
                disabled={creatingAction}
              >
                Cancel
              </button>
              <button
                className="btn-create"
                onClick={handleSubmitAction}
                disabled={creatingAction || !actionForm.title || !actionForm.dueDate}
              >
                {creatingAction ? 'Creating...' : 'Create Action'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
