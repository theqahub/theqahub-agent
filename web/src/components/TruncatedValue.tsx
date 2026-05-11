interface TruncatedValueProps {
  value: string;
  maxLength?: number;
  className?: string;
  copyLabel?: string;
  copyAriaLabel?: string;
}

export function TruncatedValue({ value, maxLength = 72, className, copyLabel = "Copy", copyAriaLabel = "copy value" }: TruncatedValueProps) {
  const truncated = value.length > maxLength ? `${value.slice(0, maxLength)}...` : value;

  async function handleCopy(event: React.MouseEvent<HTMLButtonElement>) {
    event.stopPropagation();
    await navigator.clipboard.writeText(value);
  }

  return (
    <div className={`truncated-inline ${className ?? ""}`}>
      <span title={value} className="truncated-text">
        {truncated}
      </span>
      <button className="icon-button" onClick={handleCopy} type="button" aria-label={copyAriaLabel}>
        {copyLabel}
      </button>
    </div>
  );
}
