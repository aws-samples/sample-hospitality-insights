import './Skeleton.css';

interface SkeletonProps {
  width?: string;
  height?: string;
  borderRadius?: string;
  className?: string;
}

export function Skeleton({ width = '100%', height = '1rem', borderRadius = '4px', className = '' }: SkeletonProps) {
  return (
    <div
      className={`skeleton ${className}`}
      style={{ width, height, borderRadius }}
    />
  );
}

// Pre-built card shell
export function SkeletonCard({ children, className = '' }: { children: React.ReactNode; className?: string }) {
  return <div className={`skeleton-card ${className}`}>{children}</div>;
}
