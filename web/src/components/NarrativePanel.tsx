import { DiscoveryNarrative } from "../lib/semantic-workspace";

interface NarrativePanelProps {
  narrative: DiscoveryNarrative;
}

export function NarrativePanel({ narrative }: NarrativePanelProps) {
  return (
    <section className="panel panel-full narrative-panel">
      <div className="narrative-copy">
        <p className="eyebrow">{narrative.eyebrow}</p>
        <h2>{narrative.title}</h2>
        <p className="narrative-summary">{narrative.summary}</p>
        <ul className="narrative-bullets">
          {narrative.bullets.map((bullet) => (
            <li key={bullet}>{bullet}</li>
          ))}
        </ul>
      </div>
      <div className="narrative-sidebar">
        <div className="narrative-metrics">
          {narrative.metrics.map((metric) => (
            <article className="mini-metric" key={metric.label}>
              <span>{metric.label}</span>
              <strong>{metric.value}</strong>
            </article>
          ))}
        </div>
        <div className="narrative-opportunities">
          {narrative.opportunities.map((opportunity) => (
            <span className="tag-chip emphasized" key={opportunity}>
              {opportunity}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
