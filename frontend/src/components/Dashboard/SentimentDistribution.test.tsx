import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { SentimentDistribution } from './SentimentDistribution';
import type { PlatformMetrics } from '../../types';

describe('SentimentDistribution', () => {
  const mockPlatforms: PlatformMetrics[] = [
    {
      platform: 'twitter',
      totalPosts: 100,
      sentimentDistribution: { positive: 50, negative: 30, neutral: 20 },
      topKeywords: [{ keyword: 'test', count: 10 }],
      topHashtags: [{ hashtag: '#test', count: 5 }],
    },
    {
      platform: 'reddit',
      totalPosts: 80,
      sentimentDistribution: { positive: 40, negative: 25, neutral: 15 },
      topKeywords: [],
      topHashtags: [],
    },
  ];

  it('renders sentiment distribution chart', () => {
    render(<SentimentDistribution platforms={mockPlatforms} />);
    
    expect(screen.getByText(/sentiment distribution by platform/i)).toBeInTheDocument();
  });

  it('displays all platforms', () => {
    render(<SentimentDistribution platforms={mockPlatforms} />);
    
    // Check if platform names are in the document
    expect(screen.getByText('twitter')).toBeInTheDocument();
    expect(screen.getByText('reddit')).toBeInTheDocument();
  });

  it('renders with empty platforms array', () => {
    render(<SentimentDistribution platforms={[]} />);
    
    expect(screen.getByText(/sentiment distribution by platform/i)).toBeInTheDocument();
  });
});
