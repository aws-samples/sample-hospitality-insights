import type { KeywordRanking } from '../../types';
import './ContentIntelligence.css';

interface KeywordRankingsProps {
  keywords: KeywordRanking[];
}

export function KeywordRankings({ keywords }: KeywordRankingsProps) {
  if (keywords.length === 0) {
    return (
      <div className="ci-card">
        <h2>Top Keywords by Negative Sentiment</h2>
        <p className="no-data">No keyword data available for this period.</p>
      </div>
    );
  }

  const maxNeg = Math.max(...keywords.map(k => k.negative), 1);

  return (
    <div className="ci-card">
      <h2>Top Keywords by Negative Sentiment</h2>
      <div className="keyword-list">
        {keywords.map((kw, i) => {
          const negPct = kw.total > 0 ? Math.round((kw.negative / kw.total) * 100) : 0;
          const barWidth = Math.round((kw.negative / maxNeg) * 100);
          return (
            <div key={kw.keyword} className="keyword-row">
              <div className="keyword-meta">
                <span className="keyword-rank">#{i + 1}</span>
                <span className="keyword-name">{kw.keyword}</span>
                <span className="keyword-neg-pct" style={{ color: negPct >= 50 ? '#ef4444' : negPct >= 30 ? '#f97316' : '#64748b' }}>
                  {negPct}% neg
                </span>
              </div>
              <div className="keyword-bar-track">
                <div className="keyword-bar-fill" style={{ width: `${barWidth}%` }} />
              </div>
              <div className="keyword-counts">
                <span className="count-neg">{kw.negative} neg</span>
                <span className="count-sep">·</span>
                <span className="count-pos">{kw.positive} pos</span>
                <span className="count-sep">·</span>
                <span className="count-neu">{kw.neutral} neu</span>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
