import { Skeleton, SkeletonCard } from './Skeleton';

function ChartCardSkeleton({ height = '280px' }: { height?: string }) {
  return (
    <SkeletonCard>
      <Skeleton width="45%" height="1.25rem" style={{ marginBottom: '1rem' }} />
      <Skeleton width="100%" height={height} borderRadius="6px" />
    </SkeletonCard>
  );
}

function KeywordListSkeleton() {
  return (
    <SkeletonCard>
      <Skeleton width="40%" height="1.25rem" style={{ marginBottom: '1rem' }} />
      {Array.from({ length: 8 }).map((_, i) => (
        <div key={i} style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '0.5rem 0', borderBottom: '1px solid #f1f5f9' }}>
          <Skeleton width={`${50 + Math.random() * 25}%`} height="0.875rem" />
          <Skeleton width="15%" height="0.875rem" />
        </div>
      ))}
    </SkeletonCard>
  );
}

function HeatmapSkeleton() {
  return (
    <SkeletonCard>
      <Skeleton width="50%" height="1.25rem" style={{ marginBottom: '1rem' }} />
      <Skeleton width="100%" height="160px" borderRadius="6px" />
    </SkeletonCard>
  );
}

export function ContentIntelligenceSkeleton() {
  return (
    <div className="ci-container">
      <div className="ci-header">
        <Skeleton width="240px" height="2rem" />
        <div style={{ display: 'flex', gap: '0.5rem' }}>
          {[1, 2, 3].map(i => <Skeleton key={i} width="80px" height="2rem" borderRadius="6px" />)}
        </div>
      </div>
      <div className="ci-grid">
        <KeywordListSkeleton />
        <ChartCardSkeleton height="280px" />
        <ChartCardSkeleton height="260px" />
        <ChartCardSkeleton height="240px" />
        <HeatmapSkeleton />
        <HeatmapSkeleton />
      </div>
    </div>
  );
}
