import { ModeSpotlight } from "../lib/discovery-insights";

interface ModeSpotlightPanelProps {
  spotlight: ModeSpotlight;
}

export function ModeSpotlightPanel({ spotlight }: ModeSpotlightPanelProps) {
  return (
    <section className="panel panel-full mode-spotlight">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{spotlight.title}</h2>
          <p className="panel-description">{spotlight.description}</p>
        </div>
      </div>
      <div className="chips-row">
        {spotlight.highlightedSignals.map((signal) => (
          <span className="tag-chip emphasized" key={signal}>
            {signal}
          </span>
        ))}
      </div>
    </section>
  );
}
