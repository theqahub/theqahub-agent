import { Language } from "../copy";
import { QaRiskCard } from "../lib/qa-report";
import { PanelShell } from "./PanelShell";

interface CriticalQaRisksPanelProps {
  risks: QaRiskCard[];
  language: Language;
}

export function CriticalQaRisksPanel({ risks, language }: CriticalQaRisksPanelProps) {
  return (
    <PanelShell
      storageKey="panel:qa-risks"
      className="panel-full"
      title={text(language, "Riesgos QA críticos", "Critical QA Risks")}
      description={text(
        language,
        "Riesgos funcionales y de cobertura que merecen atención prioritaria antes de automatizar.",
        "Functional and coverage risks that deserve priority attention before automation.",
      )}
      count={risks.length}
    >
      <div className="stack-list">
        {risks.map((risk) => (
          <article className="list-card risk-card" key={risk.id}>
            <div className="finding-row">
              <span className={`severity-badge severity-${risk.severity}`}>{risk.severity}</span>
              <h3>{risk.title}</h3>
            </div>
            <p className="content-wrap">{risk.summary}</p>
            <div className="risk-block">
              <span className="section-kicker">{text(language, "Impacto potencial", "Potential impact")}</span>
              <p className="muted content-wrap">{risk.impact}</p>
            </div>
            <div className="risk-block">
              <span className="section-kicker">{text(language, "Recomendado", "Recommended")}</span>
              <p className="muted content-wrap">{risk.recommendation}</p>
            </div>
            {risk.evidence.length ? (
              <div className="risk-block">
                <span className="section-kicker">{text(language, "Detectado", "Detected")}</span>
                <ul className="plain-list compact-list">
                  {risk.evidence.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
            ) : null}
          </article>
        ))}
      </div>
    </PanelShell>
  );
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}
