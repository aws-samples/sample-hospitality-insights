import { Skeleton, SkeletonCard } from './Skeleton';

export function HistoricalSkeleton() {
  return (
    <div className="historical-container">
      <div className="historical-header">
        <Skeleton width="220px" height="2rem" />
      </div>
      <div className="historical-layout">
        {/* Filter panel */}
        <SkeletonCard>
          <Skeleton width="50%" height="1.1rem" style={{ marginBottom: '1.5rem' }} />
          {[1, 2, 3, 4].map(i => (
            <div key={i} style={{ marginBottom: '1.5rem' }}>
              <Skeleton width="40%" height="0.875rem" style={{ marginBottom: '0.75rem' }} />
              <div style={{ display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
                {[1, 2, 3].map(j => <Skeleton key={j} width="100%" height="2rem" borderRadius="4px" />)}
              </div>
            </div>
          ))}
        </SkeletonCard>

        {/* Main content */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1.5rem' }}>
          <SkeletonCard>
            <Skeleton width="40%" height="1.25rem" style={{ marginBottom: '1rem' }} />
            <Skeleton width="100%" height="300px" borderRadius="6px" />
          </SkeletonCard>
          <SkeletonCard>
            <Skeleton width="35%" height="1.25rem" style={{ marginBottom: '1rem' }} />
            <Skeleton width="100%" height="260px" borderRadius="6px" />
          </SkeletonCard>
        </div>
      </div>
    </div>
  );
}
