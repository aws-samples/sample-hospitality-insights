import { useState, useEffect } from 'react';
import { fetchHistoricalData } from '../services/api';
import { FilterPanel } from '../components/Historical/FilterPanel';
import { TrendChart } from '../components/Historical/TrendChart';
import { VolumeOverlayChart } from '../components/Historical/VolumeOverlayChart';
import { PostsList } from '../components/Historical/PostsList';
import { HistoricalSkeleton } from '../components/Skeleton/HistoricalSkeleton';
import { InfoPanel } from '../components/InfoPanel/InfoPanel';
import type { TimePeriod, Platform, SentimentType, HistoricalData } from '../types';
import '../components/Historical/Historical.css';

export function HistoricalTrends() {
  const [timePeriod, setTimePeriod] = useState<TimePeriod>('24h');
  const [selectedPlatforms, setSelectedPlatforms] = useState<Platform[]>([]);
  const [selectedSentiments, setSelectedSentiments] = useState<SentimentType[]>([]);
  const [keywords, setKeywords] = useState('');
  const [data, setData] = useState<HistoricalData | null>(null);
  const [loading, setLoading] = useState(false);
  const [isFirstLoad, setIsFirstLoad] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [currentPage, setCurrentPage] = useState(1);
  const postsPerPage = 10;

  const loadData = async (page: number = 1) => {
    setLoading(true);
    setError(null);
    
    try {
      const keywordArray = keywords
        .split(',')
        .map(k => k.trim())
        .filter(k => k.length > 0);
      
      const offset = (page - 1) * postsPerPage;
      
      console.log('[HistoricalTrends] Fetching with params:', {
        timePeriod,
        selectedPlatforms,
        selectedSentiments,
        keywordArray,
        postsLimit: postsPerPage,
        postsOffset: offset
      });
      
      const historicalData = await fetchHistoricalData(
        timePeriod,
        selectedPlatforms.length > 0 ? selectedPlatforms : undefined,
        selectedSentiments.length > 0 ? selectedSentiments : undefined,
        keywordArray.length > 0 ? keywordArray : undefined,
        postsPerPage,
        offset
      );
      
      console.log('[HistoricalTrends] Received data:', historicalData);
      setData(historicalData);
      setCurrentPage(page);
      setIsFirstLoad(false);
    } catch (err: any) {
      console.error('[HistoricalTrends] Error:', err);
      setError(err.message || 'Failed to load historical data');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData(1);
  }, []);

  const handleApplyFilters = () => {
    setCurrentPage(1);
    loadData(1);
  };

  const handleNextPage = () => {
    if (data?.hasMore) {
      loadData(currentPage + 1);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  };

  const handlePreviousPage = () => {
    if (currentPage > 1) {
      loadData(currentPage - 1);
      window.scrollTo({ top: 0, behavior: 'smooth' });
    }
  };

  const handleExportCSV = () => {
    if (!data || data.posts.length === 0) return;

    const headers = ['Timestamp', 'Platform', 'Author', 'Content', 'Sentiment', 'Score', 'Keywords', 'Hashtags'];
    const rows = data.posts.map(post => [
      new Date(post.timestamp).toISOString(),
      post.platform,
      post.author,
      post.content.replace(/"/g, '""'), // Escape quotes
      post.sentiment.type,
      post.sentiment.score.toFixed(2),
      post.keywordMatches.join('; '),
      post.hashtagMatches.join('; '),
    ]);

    const csv = [
      headers.join(','),
      ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');

    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sentiment-data-${timePeriod}-${Date.now()}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleExportJSON = () => {
    if (!data) return;

    const json = JSON.stringify(data, null, 2);
    const blob = new Blob([json], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `sentiment-data-${timePeriod}-${Date.now()}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="historical-container">
      <div className="historical-header">
        <h1>Historical Trends <InfoPanel title="Historical Trends" description={"Historical Trends lets you explore and analyze past sentiment data with flexible filtering. This is where you go to investigate patterns, compare time periods, and export data for reporting.\nUse the Filter Panel on the left to narrow your view by time period (24h, 48h, 7 days, 30 days), platform (Twitter, Reddit, TripAdvisor), sentiment type (positive, negative, neutral, mixed), and keywords.\nThe Trend Chart shows sentiment distribution over time as a stacked area chart, so you can visually spot spikes or shifts in sentiment.\nThe Volume Overlay Chart shows total post volume over the same time period, helping you distinguish between a genuine sentiment shift and a volume spike.\nThe Posts List shows individual posts matching your filters, with content, author, platform, sentiment score, and matched keywords highlighted. Posts are paginated for easy browsing.\nYou can export the current filtered data as CSV or JSON using the export buttons — useful for sharing with stakeholders or importing into other tools.\nAll data is retained for 90 days in DynamoDB before being archived to S3 Glacier."} /></h1>
      </div>

      <div className="historical-layout">
        <FilterPanel
          timePeriod={timePeriod}
          selectedPlatforms={selectedPlatforms}
          selectedSentiments={selectedSentiments}
          keywords={keywords}
          onTimePeriodChange={setTimePeriod}
          onPlatformsChange={setSelectedPlatforms}
          onSentimentsChange={setSelectedSentiments}
          onKeywordsChange={setKeywords}
          onApply={handleApplyFilters}
        />

        <div className="historical-content">
          {loading && isFirstLoad && <HistoricalSkeleton />}

          {loading && !isFirstLoad && (
            <div className="loading-container">
              <div className="loading-spinner"></div>
              <p>Loading historical data...</p>
            </div>
          )}

          {error && (
            <div className="error-message">
              <strong>Error:</strong> {error}
            </div>
          )}

          {!loading && !error && data && (
            <>
              <div className="export-section">
                <button onClick={handleExportCSV} className="btn-export">
                  Export CSV
                </button>
                <button onClick={handleExportJSON} className="btn-export">
                  Export JSON
                </button>
              </div>

              <TrendChart dataPoints={data.dataPoints} />
              <VolumeOverlayChart dataPoints={data.dataPoints} />
              <PostsList 
                key={`page-${currentPage}`}
                posts={data.posts} 
                totalPosts={data.totalPosts}
                currentPage={currentPage}
                hasMore={data.hasMore}
                onNextPage={handleNextPage}
                onPreviousPage={handlePreviousPage}
                loading={loading}
                searchTerms={keywords.split(',').map(k => k.trim()).filter(k => k.length > 0)}
              />
            </>
          )}
        </div>
      </div>
    </div>
  );
}
