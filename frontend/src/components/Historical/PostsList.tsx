import { useState } from 'react';
import type { AnalysisResult } from '../../types';
import './Historical.css';

interface PostsListProps {
  posts: AnalysisResult[];
  totalPosts: number;
  currentPage: number;
  hasMore: boolean;
  onNextPage: () => void;
  onPreviousPage: () => void;
  loading: boolean;
  searchTerms?: string[];
}

export function PostsList({ posts, totalPosts, currentPage, hasMore, onNextPage, onPreviousPage, loading, searchTerms = [] }: PostsListProps) {
  const [expandedPost, setExpandedPost] = useState<string | null>(null);

  // Count posts vs comments on current page
  const pagePostCount = posts.filter(p => !p.commentId).length;
  const pageCommentCount = posts.filter(p => p.commentId).length;
  
  console.log('[PostsList] Rendering with:', {
    totalPosts,
    currentPage,
    postsLength: posts.length,
    pagePostCount,
    pageCommentCount,
    samplePost: posts[0]
  });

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

  const formatTimestamp = (timestamp: number) => {
    return new Date(timestamp).toLocaleString();
  };

  const highlightMatches = (content: string, keywords: string[], hashtags: string[]) => {
    let highlighted = content;
    
    // Highlight search terms first (light green), so they take priority
    searchTerms.forEach(term => {
      const regex = new RegExp(`(${term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
      highlighted = highlighted.replace(regex, '<mark class="search-match">$1</mark>');
    });

    // Highlight keywords
    keywords.forEach(keyword => {
      const regex = new RegExp(`(${keyword.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
      highlighted = highlighted.replace(regex, '<mark class="keyword-match">$1</mark>');
    });
    
    // Highlight hashtags
    hashtags.forEach(hashtag => {
      const regex = new RegExp(`(${hashtag.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')})`, 'gi');
      highlighted = highlighted.replace(regex, '<mark class="hashtag-match">$1</mark>');
    });
    
    return highlighted;
  };

  return (
    <div className="posts-list">
      <h2>
        {totalPosts} total items - Page {currentPage} showing: {pagePostCount} {pagePostCount === 1 ? 'post' : 'posts'}
        {pageCommentCount > 0 && `, ${pageCommentCount} ${pageCommentCount === 1 ? 'comment' : 'comments'}`}
      </h2>
      <div className="posts-container">
        {posts.length === 0 ? (
          <p className="no-data">No posts found for the selected filters</p>
        ) : (
          posts.map((post) => (
            <div key={post.postId} className="post-item">
              <div className="post-header">
                <div className="post-meta">
                  <span className="post-platform" data-platform={post.platform.toLowerCase()}>{post.platform}</span>
                  <span className="post-author">@{post.author}</span>
                  <span className="post-time">{formatTimestamp(post.timestamp)}</span>
                </div>
                <span 
                  className="post-sentiment"
                  style={{ color: getSentimentColor(post.sentiment.type) }}
                >
                  {post.sentiment.type}
                </span>
              </div>
              
              <div className="post-content">
                <p
                  dangerouslySetInnerHTML={{
                    __html: highlightMatches(
                      post.content,
                      post.keywordMatches,
                      post.hashtagMatches
                    ),
                  }}
                />
              </div>

              {(post.keywordMatches.length > 0 || post.hashtagMatches.length > 0) && (
                <div className="post-matches">
                  {post.keywordMatches.length > 0 && (
                    <div className="matches-group">
                      <span className="matches-label">Keywords:</span>
                      {post.keywordMatches.map((keyword, i) => (
                        <span key={i} className="match-tag keyword">{keyword}</span>
                      ))}
                    </div>
                  )}
                  {post.hashtagMatches.length > 0 && (
                    <div className="matches-group">
                      <span className="matches-label">Hashtags:</span>
                      {post.hashtagMatches.map((hashtag, i) => (
                        <span key={i} className="match-tag hashtag">{hashtag}</span>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <button
                className="post-expand-btn"
                onClick={() => setExpandedPost(expandedPost === post.postId ? null : post.postId)}
              >
                {expandedPost === post.postId ? 'Hide Details' : 'Show Details'}
              </button>

              {expandedPost === post.postId && (
                <div className="post-details">
                  <div className="detail-row">
                    <span className="detail-label">Type:</span>
                    <span>{post.commentId ? 'Comment' : 'Post'}</span>
                  </div>
                  <div className="detail-row">
                    <span className="detail-label">Sentiment Score:</span>
                    <span>{(post.sentiment.score * 100).toFixed(1)}%</span>
                  </div>
                  <div className="detail-row">
                    <span className="detail-label">Issue Type:</span>
                    <span>{post.issueClassification.type}</span>
                  </div>
                  <div className="detail-row">
                    <span className="detail-label">Sentiment Scores:</span>
                    <div className="sentiment-scores">
                      <span>Positive: {(post.sentiment.scores.positive * 100).toFixed(0)}%</span>
                      <span>Negative: {(post.sentiment.scores.negative * 100).toFixed(0)}%</span>
                      <span>Neutral: {(post.sentiment.scores.neutral * 100).toFixed(0)}%</span>
                    </div>
                  </div>
                  <div className="detail-row">
                    <span className="detail-label">Original Post:</span>
                    <a href={post.url} target="_blank" rel="noopener noreferrer">
                      View on {post.platform}
                    </a>
                  </div>
                </div>
              )}
            </div>
          ))
        )}
      </div>
      
      {(currentPage > 1 || hasMore) && (
        <div className="pagination">
          <button 
            className="pagination-button"
            onClick={onPreviousPage}
            disabled={currentPage === 1 || loading}
          >
            ← Previous
          </button>
          
          <div className="pagination-info">
            Page {currentPage} ({posts.length} items)
          </div>
          
          <button 
            className="pagination-button"
            onClick={onNextPage}
            disabled={!hasMore || loading}
          >
            Next →
          </button>
        </div>
      )}
    </div>
  );
}
