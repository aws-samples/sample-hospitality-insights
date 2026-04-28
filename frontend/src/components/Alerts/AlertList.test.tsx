import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { AlertList } from './AlertList';
import type { Alert } from '../../types';

// Mock fetch
global.fetch = jest.fn();

const mockAlerts: Alert[] = [
  {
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
    samplePosts: [],
    notes: []
  },
  {
    alertId: 'facebook#brand#1640000100000',
    timestamp: 1640000100000,
    platform: 'facebook',
    issueType: 'brand',
    severity: 'medium',
    status: 'acknowledged',
    sentimentMetrics: {
      current: {
        positive: 15,
        negative: 30,
        neutral: 25,
        total: 70,
        negative_percentage: 42.9
      },
      baseline: {
        positive: 25,
        negative: 15,
        neutral: 30,
        total: 70,
        negative_percentage: 21.4
      }
    },
    samplePosts: [],
    notes: []
  }
];

describe('AlertList', () => {
  beforeEach(() => {
    (global.fetch as jest.Mock).mockClear();
    localStorage.setItem('idToken', 'test-token');
  });

  it('renders loading state initially', () => {
    (global.fetch as jest.Mock).mockImplementation(() => new Promise(() => {}));
    
    render(<AlertList />);
    
    expect(screen.getByText(/loading alerts/i)).toBeInTheDocument();
  });

  it('fetches and displays alerts', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
      expect(screen.getByText(/facebook/i)).toBeInTheDocument();
    });
  });

  it('displays error message on fetch failure', async () => {
    (global.fetch as jest.Mock).mockResolvedValueOnce({
      ok: false,
      status: 500
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/failed to fetch alerts/i)).toBeInTheDocument();
    });
  });

  it('filters alerts by platform', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
    });
    
    const platformSelect = screen.getByLabelText(/platform/i);
    fireEvent.change(platformSelect, { target: { value: 'twitter' } });
    
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('platform=twitter'),
        expect.any(Object)
      );
    });
  });

  it('filters alerts by severity', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
    });
    
    const severitySelect = screen.getByLabelText(/severity/i);
    fireEvent.change(severitySelect, { target: { value: 'high' } });
    
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledWith(
        expect.stringContaining('severity=high'),
        expect.any(Object)
      );
    });
  });

  it('searches alerts by query', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
      expect(screen.getByText(/facebook/i)).toBeInTheDocument();
    });
    
    const searchInput = screen.getByPlaceholderText(/search alerts/i);
    fireEvent.change(searchInput, { target: { value: 'twitter' } });
    
    // Facebook should be filtered out
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
      expect(screen.queryByText(/facebook/i)).not.toBeInTheDocument();
    });
  });

  it('displays severity badges correctly', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText('HIGH')).toBeInTheDocument();
      expect(screen.getByText('MEDIUM')).toBeInTheDocument();
    });
  });

  it('displays status badges correctly', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText('new')).toBeInTheDocument();
      expect(screen.getByText('acknowledged')).toBeInTheDocument();
    });
  });

  it('calls onAlertSelect when alert is clicked', async () => {
    const onAlertSelect = jest.fn();
    
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList onAlertSelect={onAlertSelect} />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
    });
    
    const alertCard = screen.getByText(/twitter/i).closest('.alert-card');
    if (alertCard) {
      fireEvent.click(alertCard);
    }
    
    expect(onAlertSelect).toHaveBeenCalledWith(expect.objectContaining({
      platform: 'twitter'
    }));
  });

  it('refreshes alerts when refresh button is clicked', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: mockAlerts, count: 2 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/twitter/i)).toBeInTheDocument();
    });
    
    const refreshButton = screen.getByText(/refresh/i);
    fireEvent.click(refreshButton);
    
    // Should call fetch again
    await waitFor(() => {
      expect(global.fetch).toHaveBeenCalledTimes(2);
    });
  });

  it('displays no alerts message when list is empty', async () => {
    (global.fetch as jest.Mock).mockResolvedValue({
      ok: true,
      json: async () => ({ alerts: [], count: 0 })
    });
    
    render(<AlertList />);
    
    await waitFor(() => {
      expect(screen.getByText(/no alerts found/i)).toBeInTheDocument();
    });
  });
});
