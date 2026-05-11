import { Language } from "../copy";
import { formatSuitePriority, QaSuiteCard } from "../lib/qa-report";
import { PanelShell } from "./PanelShell";

interface SuggestedTestSuitesPanelProps {
  suites: QaSuiteCard[];
  language: Language;
}

export function SuggestedTestSuitesPanel({ suites, language }: SuggestedTestSuitesPanelProps) {
  return (
    <PanelShell
      storageKey="panel:test-suites"
      className="panel-full"
      title={text(language, "Suites de testing sugeridas", "Suggested Test Suites")}
      description={text(
        language,
        "Suites candidatas listas para convertir en automatización o backlog QA.",
        "Candidate suites ready to become automation or QA backlog.",
      )}
      count={suites.length}
    >
      <div className="suite-grid">
        {suites.map((suite) => (
          <article className="list-card suite-card" key={suite.id}>
            <div className="suite-head">
              <div>
                <h3>{suite.name}</h3>
                <p className="muted">{suite.rationale}</p>
              </div>
              <div className="suite-metrics">
                <span className="priority-badge">{suite.priority}</span>
                <strong>{suite.scenarioCount}</strong>
                <small>{text(language, "escenarios", "scenarios")}</small>
              </div>
            </div>
            <div className="suite-footer">
              <span className="section-kicker">{formatSuitePriority(suite.priority, language)}</span>
              <ul className="plain-list compact-list">
                {suite.includes.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>
          </article>
        ))}
      </div>
    </PanelShell>
  );
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}
