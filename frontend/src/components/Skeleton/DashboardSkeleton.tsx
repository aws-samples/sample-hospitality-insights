import { Skeleton, SkeletonCard } from './Skeleton';
import './DashboardSkeleton.css';

function ChartCardSkeleton({ height = '300px' }: { height?: string }) {
  return (
    <SkeletonCard>
      <Skeleton width="45%" height="1.25rem" className="sk-mb" />
      <Skeleton width="100%" height={height} borderRadius="6px" />
    </SkeletonCard>
  );
}

function ListCardSkeleton({ rows = 5 }: { rows?: number }) {
  return (
    <SkeletonCard>
      <Skeleton width="40%" height="1.25rem" className="sk-mb" />
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="sk-list-row">
          <Skeleton width="60%" height="0.875rem" />
          <Skeleton width="20%" height="0.875rem" />
        </div>
      ))}
    </SkeletonCard>
  );
}

function StatCardSkeleton() {
  return (
    <SkeletonCard className="sk-stat-card">
      <Skeleton width="50%" height="1rem" className="sk-mb-sm" />
      <Skeleton width="70%" height="2.5rem" className="sk-mb-sm" />
      <Skeleton width="40%" height="0.75rem" />
    </SkeletonCard>
  );
}

export function DashboardSkeleton() {
  return (
    <div className="dashboard-container">
      <div className="dashboard-header">
        <Skeleton width="220px" height="2rem" />
        <Skeleton width="280px" height="1rem" />
      </div>

      {/* Sentiment distribution */}
      <div className="dashboard-grid">
        <ChartCardSkeleton height="300px" />
      </div>

      {/* Issue breakdown */}
      <div className="dashboard-grid" style={{ gridTemplateColumns: '1fr' }}>
        <ChartCardSkeleton height="260px" />
      </div>

      {/* Gauge + platform health */}
      <div className="dashboard-grid">
        <ChartCardSkeleton height="220px" />
        <div className="sk-stat-grid">
          {[1, 2, 3].map(i => <StatCardSkeleton key={i} />)}
        </div>
      </div>

      {/* Trending + alerts */}
      <div className="dashboard-grid">
        <ListCardSkeleton rows={5} />
        <ListCardSkeleton rows={4} />
      </div>
    </div>
  );
}
