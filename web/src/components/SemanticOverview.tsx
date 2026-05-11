import { ArchitectureSignal, SemanticSection } from "../lib/discovery-insights";

interface SemanticOverviewProps {
  runtimeFacts: SemanticSection;
  qaInsights: SemanticSection;
  securityHints: SemanticSection;
  architectureSignals: ArchitectureSignal[];
  ui: {
    genericSectionDescription: string;
    architectureDescription: string;
    semanticTitles: {
      architectureSignals: string;
    };
  };
}

export function SemanticOverview({
  runtimeFacts,
  qaInsights,
  securityHints,
  architectureSignals,
  ui,
}: SemanticOverviewProps) {
  return (
    <section className="semantic-grid panel-full">
      <SemanticCard section={runtimeFacts} description={ui.genericSectionDescription} />
      <SemanticCard section={qaInsights} description={ui.genericSectionDescription} />
      <SemanticCard section={securityHints} description={ui.genericSectionDescription} />
      <section className="panel semantic-card">
        <div className="panel-header panel-header-block">
          <div>
            <h2>{ui.semanticTitles.architectureSignals}</h2>
            <p className="panel-description">{ui.architectureDescription}</p>
          </div>
        </div>
        <div className="semantic-list">
          {architectureSignals.map((signal) => (
            <article className="semantic-row" key={signal.label}>
              <div>
                <h3>{signal.label}</h3>
                <p className="muted">{signal.detail}</p>
              </div>
              <strong>{signal.value}</strong>
            </article>
          ))}
        </div>
      </section>
    </section>
  );
}

function SemanticCard({ section, description }: { section: SemanticSection; description: string }) {
  return (
    <section className="panel semantic-card">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{section.title}</h2>
          <p className="panel-description">{description}</p>
        </div>
      </div>
      <div className="semantic-list">
        {section.items.map((item) => (
          <article className="semantic-row" key={item.label}>
            <span>{item.label}</span>
            <strong className={`tone-${item.tone ?? "neutral"}`}>{item.value}</strong>
          </article>
        ))}
      </div>
    </section>
  );
}
