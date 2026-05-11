import { Language } from "../copy";
import { formatStrategyConfidence, QaStrategyCard } from "../lib/qa-report";
import { PanelShell } from "./PanelShell";

interface TestingStrategyPanelProps {
  strategies: QaStrategyCard[];
  language: Language;
}

export function TestingStrategyPanel({ strategies, language }: TestingStrategyPanelProps) {
  return (
    <PanelShell
      storageKey="panel:qa-strategy"
      className="panel-full"
      title={text(language, "Estrategia de testing recomendada", "Recommended Testing Strategy")}
      description={text(
        language,
        "Estrategias QA priorizadas con razonamiento, prioridad y escenarios sugeridos.",
        "Prioritized QA strategies with reasoning, priority, and suggested scenarios.",
      )}
      count={strategies.length}
    >
      <div className="strategy-grid">
        {strategies.map((strategy) => (
          <article className="list-card strategy-card" key={strategy.id}>
            <div className="strategy-head">
              <div>
                <div className="finding-row">
                  <span className="priority-badge">{strategy.priority}</span>
                  <h3>{strategy.title}</h3>
                </div>
                <p className="content-wrap">{strategy.summary}</p>
              </div>
              <div className="strategy-confidence">
                <span>{text(language, "Confianza", "Confidence")}</span>
                <strong>{formatStrategyConfidence(strategy.confidence, language)}</strong>
                <small>{Math.round(strategy.confidence * 100)}%</small>
              </div>
            </div>

            <div className="strategy-columns">
              <div>
                <span className="section-kicker">{text(language, "Recomendado porque", "Recommended because")}</span>
                <ul className="plain-list compact-list">
                  {strategy.reasoning.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </div>
              <div>
                <span className="section-kicker">{text(language, "Escenarios sugeridos", "Suggested scenarios")}</span>
                <ul className="plain-list compact-list">
                  {strategy.suggestedScenarios.map((scenario) => (
                    <li key={scenario}>{scenario}</li>
                  ))}
                </ul>
              </div>
            </div>

            <div className="strategy-risk-strip">
              <span className="section-kicker">{text(language, "Riesgo asociado", "Associated risk")}</span>
              <p className="muted content-wrap">{strategy.associatedRisk}</p>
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
