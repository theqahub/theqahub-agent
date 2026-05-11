interface DiscoveryProgressPanelProps {
  title: string;
  description: string;
  progressLabel: string;
  progress: number;
  currentStage: string;
  stages: readonly string[];
}

export function DiscoveryProgressPanel({
  title,
  description,
  progressLabel,
  progress,
  currentStage,
  stages,
}: DiscoveryProgressPanelProps) {
  const safeProgress = Math.max(0, Math.min(100, Math.round(progress)));

  return (
    <section className="panel discovery-progress-panel">
      <div className="discovery-progress-header">
        <div>
          <p className="eyebrow">{title}</p>
          <p className="discovery-progress-description">{description}</p>
        </div>
        <div className="discovery-progress-value">
          <span>{progressLabel}</span>
          <strong>{safeProgress}%</strong>
        </div>
      </div>

      <div className="discovery-progress-track" aria-hidden="true">
        <span className="discovery-progress-fill" style={{ width: `${safeProgress}%` }} />
      </div>

      <div className="discovery-progress-stage">
        <span className="section-kicker">{currentStage}</span>
      </div>

      <ol className="discovery-progress-steps">
        {stages.map((stage, index) => {
          const state =
            index < stages.indexOf(currentStage)
              ? "done"
              : stage === currentStage
                ? "active"
                : "pending";
          return (
            <li className={`discovery-progress-step ${state}`} key={stage}>
              <span className="discovery-progress-dot" />
              <span>{stage}</span>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
