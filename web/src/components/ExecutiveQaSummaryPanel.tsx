import { DiscoveryResult } from "../api";
import { Language } from "../copy";
import { QaExecutiveSummary } from "../lib/qa-report";

interface ExecutiveQaSummaryPanelProps {
  summary: QaExecutiveSummary;
  language: Language;
  result: DiscoveryResult;
  discoveryUi: {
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

export function ExecutiveQaSummaryPanel({ summary, language, result, discoveryUi }: ExecutiveQaSummaryPanelProps) {
  const topSuite = summary.topSuite;
  const decisionRail = summary.decisionRail;
  const runtimeDetected = (result.runtime_discovery?.rendering_signals?.length ?? 0) > 0;
  const whyFirst = [
    summary.nextMoves[0],
    summary.nextMoves[1],
    decisionRail?.biggestRisk,
  ].filter(Boolean) as string[];
  const coverageItems = topSuite?.scenarios?.slice(0, 3) ?? summary.criticalAreas.slice(0, 3);
  const explorationFacts = [
    { label: discoveryUi.internalLinks, value: String(result.internal_links?.length ?? 0) },
    { label: discoveryUi.flows, value: String(result.navigation_flows?.length ?? 0) },
    { label: discoveryUi.forms, value: String(result.forms?.length ?? 0) },
    { label: discoveryUi.apis, value: String(result.structured_evidence?.api_candidates?.length ?? 0) },
    { label: discoveryUi.providers, value: String(result.network_capture?.third_party_summary?.length ?? 0) },
  ];

  return (
    <section className="qa-hero-grid">
      <article className="panel qa-report-card">
        <p className="eyebrow">{language === "es" ? "Informe QA" : "QA Report"}</p>
        <h2>{summary.targetName}</h2>
        <p className="qa-hero-subtitle">{summary.subtitle}</p>

        <div className="qa-exploration-strip">
          <div className="qa-exploration-meta">
            <div className="qa-exploration-meta-item">
              <span className="section-kicker">{discoveryUi.loadedUrl}</span>
              <strong>{stripProtocol(result.target?.final_url ?? result.target?.url ?? "-")}</strong>
            </div>
            <div className="qa-exploration-meta-item">
              <span className="section-kicker">{discoveryUi.pageTitle}</span>
              <strong>{result.target?.title ?? label(language, "Sin título detectado", "No title detected")}</strong>
            </div>
            <div className="qa-exploration-meta-item">
              <span className="section-kicker">{discoveryUi.runtime}</span>
              <strong>{runtimeDetected ? discoveryUi.runtimeDetected : discoveryUi.runtimeUnavailable}</strong>
            </div>
          </div>

          <div className="qa-exploration-facts">
            {explorationFacts.map((fact) => (
              <div className="qa-exploration-fact" key={fact.label}>
                <span>{fact.label}</span>
                <strong>{fact.value}</strong>
              </div>
            ))}
          </div>
        </div>

        <div className="qa-hero-badges">
          <span className="hero-chip">
            {label(language, "Complejidad QA", "QA Complexity")}: <strong>{summary.qaComplexity}</strong>
          </span>
          <span className="hero-chip">
            {label(language, "Riesgo global", "Global risk")}: <strong>{summary.globalRisk}</strong>
          </span>
        </div>
        <p className="qa-hero-need">{summary.testingNeed}</p>

        <div className="qa-report-footer">
          <div className="qa-report-footer-block">
            <span className="section-kicker">{label(language, "Áreas QA críticas", "Critical QA areas")}</span>
            <div className="hero-chip-list">
              {summary.criticalAreas.slice(0, 3).map((area) => (
                <span className="hero-chip hero-chip-accent" key={area}>{area}</span>
              ))}
            </div>
          </div>
          <div className="qa-report-footer-block">
            <span className="section-kicker">{label(language, "Lectura ejecutiva", "Executive read")}</span>
            <ul className="plain-list compact-list qa-next-moves-list">
              <li>{summary.nextMoves[0] ?? label(language, "Priorizar smoke y regresión visible", "Prioritize smoke and visible regression coverage")}</li>
              <li>{summary.nextMoves[1] ?? label(language, "Convertir los riesgos principales en suites", "Turn the main risks into suites")}</li>
            </ul>
          </div>
        </div>
      </article>

      <article className="panel qa-action-card">
        <div className="qa-action-card-header">
          <div>
            <p className="eyebrow">{label(language, "Siguiente mejor acción QA", "Next Best QA Action")}</p>
            <h3>{topSuite?.title ?? label(language, "Pruebas smoke", "Smoke Testing")}</h3>
            <p className="qa-action-summary">
              {topSuite?.rationale ?? label(language, "Convierte el discovery inicial en una primera suite accionable.", "Turn the initial discovery into a first actionable suite.")}
            </p>
          </div>
          <div className="qa-action-metrics">
            {topSuite ? <span className="priority-badge">{topSuite.priority}</span> : null}
            {topSuite ? <span className="small-badge">{Math.round(topSuite.confidence * 100)}%</span> : null}
          </div>
        </div>

        <div className="qa-action-stats">
          <div className="qa-action-stat">
            <span className="section-kicker">{summary.suggestedCoverage}</span>
            <strong>{summary.estimatedScenarioCount}</strong>
            <small>{label(language, "escenarios automatizables", "automatable scenarios")}</small>
          </div>
          <div className="qa-action-stat">
            <span className="section-kicker">{label(language, "Credenciales", "Credentials")}</span>
            <strong>{decisionRail?.needsCredentials?.startsWith("Sí") || decisionRail?.needsCredentials?.startsWith("Yes") ? label(language, "Sí", "Yes") : label(language, "No", "No")}</strong>
            <small>{decisionRail?.needsCredentials ?? label(language, "No obligatorias en la primera fase", "Not required in the first phase")}</small>
          </div>
        </div>

        <div className="qa-action-module">
          <span className="section-kicker">{label(language, "Por qué empezar aquí", "Why this first")}</span>
          <ul className="plain-list compact-list">
            {whyFirst.slice(0, 3).map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        </div>

        <div className="qa-action-module">
          <span className="section-kicker">{label(language, "Qué cubre primero", "What it covers first")}</span>
          <div className="hero-chip-list">
            {coverageItems.map((item) => (
              <span className="hero-chip hero-chip-accent" key={item}>{item}</span>
            ))}
          </div>
        </div>

        <div className="qa-action-footer">
          <div className="qa-action-footer-copy">
            <span className="section-kicker">{label(language, "Generar primera suite", "Generate first suite")}</span>
            <p>
              {label(language, "Empieza por esta suite para convertir el análisis en cobertura ejecutable desde el primer paso.", "Start with this suite to turn the analysis into executable coverage from the first step.")}
            </p>
          </div>
        </div>
      </article>
    </section>
  );
}

function label(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}

function stripProtocol(value: string) {
  return value.replace(/^https?:\/\//, "");
}
