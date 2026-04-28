import type { RealtimeData } from '../../types';
import './Dashboard.css';

interface TrendingTopicsProps {
  topics: RealtimeData['trendingTopics'];
}

export function TrendingTopics({ topics }: TrendingTopicsProps) {
  const getSentimentColor = (sentiment: string) => {
    switch (sentiment) {
      case 'positive':
        return '#4ade80';
      case 'negative':
        return '#f87171';
      default:
        return '#94a3b8';
    }
  };

  return (
    <div className="dashboard-card">
      <h2>Trending Topics</h2>
      <div className="trending-list">
        {topics.length === 0 ? (
          <p className="no-data">No trending topics at the moment</p>
        ) : (
          topics.map((topic, index) => (
            <div key={index} className="trending-item">
              <div className="trending-topic">
                <span className="topic-rank">#{index + 1}</span>
                <span className="topic-name">{topic.topic}</span>
              </div>
              <div className="trending-stats">
                <span className="topic-count">{topic.count} mentions</span>
                <span 
                  className="topic-sentiment"
                  style={{ color: getSentimentColor(topic.sentiment) }}
                >
                  {topic.sentiment}
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
