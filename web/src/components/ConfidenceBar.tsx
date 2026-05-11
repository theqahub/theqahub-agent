interface ConfidenceBarProps {
  value: number;
  showLabel?: boolean;
}

export function ConfidenceBar({ value, showLabel = true }: ConfidenceBarProps) {
  const percentage = Math.round(value * 100);
  return (
    <div className="confidence-bar">
      <div className="confidence-track">
        <div className="confidence-fill" style={{ width: `${percentage}%` }} />
      </div>
      {showLabel ? <span>{percentage}%</span> : null}
    </div>
  );
}
