import type { TimePeriod, Platform, SentimentType } from '../../types';
import './Historical.css';

interface FilterPanelProps {
  timePeriod: TimePeriod;
  selectedPlatforms: Platform[];
  selectedSentiments: SentimentType[];
  keywords: string;
  onTimePeriodChange: (period: TimePeriod) => void;
  onPlatformsChange: (platforms: Platform[]) => void;
  onSentimentsChange: (sentiments: SentimentType[]) => void;
  onKeywordsChange: (keywords: string) => void;
  onApply: () => void;
}

const TIME_PERIODS: TimePeriod[] = ['24h', '7d', '30d', '90d'];
const PLATFORMS: Platform[] = ['twitter', 'reddit', 'tripadvisor'];
const SENTIMENTS: SentimentType[] = ['positive', 'negative', 'neutral'];

export function FilterPanel({
  timePeriod,
  selectedPlatforms,
  selectedSentiments,
  keywords,
  onTimePeriodChange,
  onPlatformsChange,
  onSentimentsChange,
  onKeywordsChange,
  onApply,
}: FilterPanelProps) {
  const handlePlatformToggle = (platform: Platform) => {
    if (selectedPlatforms.includes(platform)) {
      onPlatformsChange(selectedPlatforms.filter(p => p !== platform));
    } else {
      onPlatformsChange([...selectedPlatforms, platform]);
    }
  };

  const handleSentimentToggle = (sentiment: SentimentType) => {
    if (selectedSentiments.includes(sentiment)) {
      onSentimentsChange(selectedSentiments.filter(s => s !== sentiment));
    } else {
      onSentimentsChange([...selectedSentiments, sentiment]);
    }
  };

  return (
    <div className="filter-panel">
      <h3>Filters</h3>

      <div className="filter-section">
        <label>Time Period</label>
        <div className="time-period-buttons">
          {TIME_PERIODS.map(period => (
            <button
              key={period}
              className={timePeriod === period ? 'period-btn active' : 'period-btn'}
              onClick={() => onTimePeriodChange(period)}
            >
              {period}
            </button>
          ))}
        </div>
      </div>

      <div className="filter-section">
        <label>Platforms</label>
        <div className="checkbox-group">
          {PLATFORMS.map(platform => (
            <label key={platform} className="checkbox-label">
              <input
                type="checkbox"
                checked={selectedPlatforms.includes(platform)}
                onChange={() => handlePlatformToggle(platform)}
              />
              <span className="platform-name">{platform}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="filter-section">
        <label>Sentiment Types</label>
        <div className="checkbox-group">
          {SENTIMENTS.map(sentiment => (
            <label key={sentiment} className="checkbox-label">
              <input
                type="checkbox"
                checked={selectedSentiments.includes(sentiment)}
                onChange={() => handleSentimentToggle(sentiment)}
              />
              <span className="sentiment-name">{sentiment}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="filter-section">
        <label htmlFor="keywords">Keywords (comma-separated)</label>
        <input
          id="keywords"
          type="text"
          value={keywords}
          onChange={(e) => onKeywordsChange(e.target.value)}
          placeholder="e.g., outage, service, down"
          className="keywords-input"
        />
      </div>

      <button onClick={onApply} className="btn-apply">
        Apply Filters
      </button>
    </div>
  );
}
