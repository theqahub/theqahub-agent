import { DiscoveryResult } from "../api";
import { Language } from "../copy";

interface DiscoveryRunSummaryPanelProps {
  result: DiscoveryResult;
  language: Language;
  ui: {
    title: string;
    description: string;
    loadedUrl: string;
    pageTitle: string;
    runtime: string;
    runtimeDetected: string;
    runtimeUnavailable: string;
    internalLinks: string;
    flows: string;
    forms: string;
    apis: string;
    providers: string;
  };
}

export function DiscoveryRunSummaryPanel({ result, language, ui }: DiscoveryRunSummaryPanelProps) {
  const runtimeDetected = (result.runtime_discovery?.rendering_signals?.length ?? 0) > 0;
  const facts = [
    { label: ui.internalLinks, value: String(result.internal_links?.length ?? 0) },
    { label: ui.flows, value: String(result.navigation_flows?.length ?? 0) },
    { label: ui.forms, value: String(result.forms?.length ?? 0) },
    { label: ui.apis, value: String(result.structured_evidence?.api_candidates?.length ?? 0) },
    { label: ui.providers, value: String(result.network_capture?.third_party_summary?.length ?? 0) },
  ];

  return (
    <section className="panel discovery-summary-panel">
      <div className="discovery-summary-header">
        <div>
          <p className="eyebrow">{ui.title}</p>
          <p className="discovery-summary-description">{ui.description}</p>
        </div>
      </div>

      <div className="discovery-summary-meta">
        <div className="discovery-summary-meta-card">
          <span className="section-kicker">{ui.loadedUrl}</span>
          <strong>{stripProtocol(result.target?.final_url ?? result.target?.url ?? "-")}</strong>
        </div>
        <div className="discovery-summary-meta-card">
          <span className="section-kicker">{ui.pageTitle}</span>
          <strong>{result.target?.title ?? (language === "es" ? "Sin título detectado" : "No title detected")}</strong>
        </div>
        <div className="discovery-summary-meta-card">
          <span className="section-kicker">{ui.runtime}</span>
          <strong>{runtimeDetected ? ui.runtimeDetected : ui.runtimeUnavailable}</strong>
        </div>
      </div>

      <div className="discovery-summary-facts">
        {facts.map((fact) => (
          <div className="discovery-summary-fact" key={fact.label}>
            <span>{fact.label}</span>
            <strong>{fact.value}</strong>
          </div>
        ))}
      </div>
    </section>
  );
}

function stripProtocol(value: string) {
  return value.replace(/^https?:\/\//, "");
}
