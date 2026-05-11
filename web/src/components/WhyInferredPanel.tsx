import { Language } from "../copy";
import { InferenceExplanation } from "../lib/qa-report";
import { PanelShell } from "./PanelShell";

interface WhyInferredPanelProps {
  items: InferenceExplanation[];
  language: Language;
}

export function WhyInferredPanel({ items, language }: WhyInferredPanelProps) {
  return (
    <PanelShell
      storageKey="panel:why-inferred"
      className="panel-full"
      title={text(language, "Por qué inferimos esto", "Why We Inferred This")}
      description={text(
        language,
        "Explicación razonada de por qué el sistema recomienda estas prioridades QA.",
        "Reasoned explanation of why the system recommends these QA priorities.",
      )}
      count={items.length}
    >
      <div className="stack-list">
        {items.map((item) => (
          <article className="list-card" key={item.id}>
            <h3>{item.title}</h3>
            <p className="content-wrap">{item.explanation}</p>
            <ul className="plain-list compact-list">
              {item.bullets.map((bullet) => (
                <li key={bullet}>{bullet}</li>
              ))}
            </ul>
          </article>
        ))}
      </div>
    </PanelShell>
  );
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}
