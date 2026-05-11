import { DiscoveryHealth } from "../lib/discovery-insights";
import { ConfidenceBar } from "./ConfidenceBar";

interface DiscoveryHealthPanelProps {
  health: DiscoveryHealth;
  ui: {
    discoveryHealthTitle: string;
    discoveryHealthDescription: string;
  };
}

export function DiscoveryHealthPanel({ health, ui }: DiscoveryHealthPanelProps) {
  return (
    <section className="panel panel-full discovery-health">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{ui.discoveryHealthTitle}</h2>
          <p className="panel-description">{ui.discoveryHealthDescription}</p>
        </div>
      </div>
      <div className="health-score">
        <div className="health-ring">
          <strong>{Math.round(health.score * 100)}</strong>
          <span>{health.label}</span>
        </div>
        <div className="health-checks">
          {health.checks.map((check) => (
            <div className="health-check" key={check.label}>
              <div className="health-check-copy">
                <span>{check.label}</span>
                <strong>{Math.round(check.score * 100)}%</strong>
              </div>
              <ConfidenceBar value={check.score} showLabel={false} />
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
