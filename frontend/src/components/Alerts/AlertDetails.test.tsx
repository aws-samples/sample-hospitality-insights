import { render, screen, fireEvent } from '@testing-library/react';
import { AlertDetails } from './AlertDetails';
import type { Alert } from '../../types';

const mockAlert: Alert = {
  alertId: 'twitter#outage#1640000000000',
  timestamp: 1640000000000,
  platform: 'twitter',
  issueType: 'outage',
  severity: 'high',
  status: 'new',
  sentimentMetrics: {
    current: {
      positive: 10,
      negative: 60,
      neutral: 30,
      total: 100,
      negative_percentage: 60.0
    },
    baseline: {
      positive: 20,
      negative: 20,
      neutral: 40,
      total: 80,
      negative_percentage: 25.0
    }
  },
  samplePosts: [
    {
      postId: 'post1',
      content: 'Service is completely down!',
      timestamp: 1640000000000,
      author: 'user1',
      url: 'https://twitter.com/user1/status/123',
      sentiment_score: 0.85
    },
    {
      postId: 'post2',
      content: 'Cannot access my account',
      timestamp: 1640000001000,
      author: 'user2',
      url: 'https://twitter.com/user2/status/124',
      sentiment_score: 0.78
    }
  ],
  notes: ['Investigating the issue', 'Team notified']
};

describe('AlertDetails', () => {
  const mockOnClose = jest.fn();

  beforeEach(() => {
    mockOnClose.mockClear();
  });

  it('renders alert details correctly', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Alert Details')).toBeInTheDocument();
    expect(screen.getByText('HIGH')).toBeInTheDocument();
    expect(screen.getByText('new')).toBeInTheDocument();
    expect(screen.getByText('twitter')).toBeInTheDocument();
    expect(screen.getByText('outage')).toBeInTheDocument();
  });

  it('displays alert ID and timestamp', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText(mockAlert.alertId)).toBeInTheDocument();
    // Timestamp should be formatted
    expect(screen.getByText(/\d{1,2}\/\d{1,2}\/\d{4}/)).toBeInTheDocument();
  });

  it('displays current sentiment metrics', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Current Period')).toBeInTheDocument();
    expect(screen.getByText('100')).toBeInTheDocument(); // Total posts
    expect(screen.getByText(/60.*60\.0%/)).toBeInTheDocument(); // Negative count and percentage
  });

  it('displays baseline sentiment metrics', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Baseline Period')).toBeInTheDocument();
    expect(screen.getByText('80')).toBeInTheDocument(); // Total posts
    expect(screen.getByText(/20.*25\.0%/)).toBeInTheDocument(); // Negative count and percentage
  });

  it('calculates and displays change metrics', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Change')).toBeInTheDocument();
    // Should show percentage changes
    expect(screen.getByText(/\+\d+\.\d+%/)).toBeInTheDocument();
  });

  it('displays sample posts', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Sample Posts')).toBeInTheDocument();
    expect(screen.getByText('Service is completely down!')).toBeInTheDocument();
    expect(screen.getByText('Cannot access my account')).toBeInTheDocument();
    expect(screen.getByText('user1')).toBeInTheDocument();
    expect(screen.getByText('user2')).toBeInTheDocument();
  });

  it('displays post URLs as links', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    const links = screen.getAllByText(/view original post/i);
    expect(links).toHaveLength(2);
    expect(links[0]).toHaveAttribute('href', mockAlert.samplePosts[0].url);
    expect(links[1]).toHaveAttribute('href', mockAlert.samplePosts[1].url);
  });

  it('displays notes section', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('Notes')).toBeInTheDocument();
    expect(screen.getByText('Investigating the issue')).toBeInTheDocument();
    expect(screen.getByText('Team notified')).toBeInTheDocument();
  });

  it('does not display sample posts section if empty', () => {
    const alertWithoutPosts = { ...mockAlert, samplePosts: [] };
    render(<AlertDetails alert={alertWithoutPosts} onClose={mockOnClose} />);
    
    expect(screen.queryByText('Sample Posts')).not.toBeInTheDocument();
  });

  it('does not display notes section if empty', () => {
    const alertWithoutNotes = { ...mockAlert, notes: [] };
    render(<AlertDetails alert={alertWithoutNotes} onClose={mockOnClose} />);
    
    expect(screen.queryByText('Notes')).not.toBeInTheDocument();
  });

  it('calls onClose when back button is clicked', () => {
    render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    const backButton = screen.getByText(/back to alerts/i);
    fireEvent.click(backButton);
    
    expect(mockOnClose).toHaveBeenCalledTimes(1);
  });

  it('applies correct severity class', () => {
    const { container } = render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    const severityBadge = container.querySelector('.alert-high');
    expect(severityBadge).toBeInTheDocument();
  });

  it('applies correct status class', () => {
    const { container } = render(<AlertDetails alert={mockAlert} onClose={mockOnClose} />);
    
    const statusBadge = container.querySelector('.status-new');
    expect(statusBadge).toBeInTheDocument();
  });

  it('handles different severity levels', () => {
    const mediumAlert = { ...mockAlert, severity: 'medium' as const };
    const { container } = render(<AlertDetails alert={mediumAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('MEDIUM')).toBeInTheDocument();
    expect(container.querySelector('.alert-medium')).toBeInTheDocument();
  });

  it('handles different status values', () => {
    const resolvedAlert = { ...mockAlert, status: 'resolved' as const };
    const { container } = render(<AlertDetails alert={resolvedAlert} onClose={mockOnClose} />);
    
    expect(screen.getByText('resolved')).toBeInTheDocument();
    expect(container.querySelector('.status-resolved')).toBeInTheDocument();
  });
});
