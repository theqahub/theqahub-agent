import { DiscoveryResult } from "../api";
import { copy, Language } from "../copy";

interface SummaryCardsProps {
  result: DiscoveryResult;
  ui: (typeof copy)[Language];
  language: Language;
}

function confidenceLabel(
  confidence: number,
  language: Language,
) {
  if (confidence >= 0.8) return language === "es" ? "Alta confianza" : "High confidence";
  if (confidence >= 0.55) return language === "es" ? "Confianza media" : "Medium confidence";
  return language === "es" ? "Confianza baja" : "Low confidence";
}

function inferenceValue(
  value: { value: string | null; confidence: number } | undefined,
  notInferred: string,
  language: Language,
) {
  if (!value?.value) return { value: notInferred, hint: "" };
  return {
    value: `${value.value} ${language === "es" ? "detectado" : "detected"}`,
    hint: confidenceLabel(value.confidence, language),
  };
}

export function SummaryCards({ result, ui, language }: SummaryCardsProps) {
  const apiCandidates = result.structured_evidence?.api_candidates ?? [];
  const services = result.network_capture?.third_party_summary ?? [];
  const target = result.target ?? {};
  const inferences = result.inferences ?? {};

  const frontend = inferenceValue(inferences.frontend_framework, ui.summaryCards.notInferred, language);
  const appType = inferenceValue(inferences.application_type, ui.summaryCards.notInferred, language);
  const authModel = inferenceValue(inferences.auth_model, ui.summaryCards.notInferred, language);

  const cards = [
    { label: ui.summaryCards.reachable, value: target.reachable ? ui.common.yes : ui.common.no, hint: "" },
    { label: ui.summaryCards.frontend, value: frontend.value, hint: frontend.hint },
    { label: ui.summaryCards.applicationType, value: appType.value, hint: appType.hint },
    { label: ui.summaryCards.authModel, value: authModel.value, hint: authModel.hint },
    { label: ui.summaryCards.internalLinks, value: String(result.internal_links?.length ?? 0), hint: "" },
    { label: ui.summaryCards.apiCandidates, value: String(apiCandidates.length), hint: "" },
    { label: ui.summaryCards.forms, value: String(result.forms?.length ?? 0), hint: "" },
    { label: ui.summaryCards.thirdParty, value: String(services.length), hint: "" },
    { label: ui.summaryCards.navigationFlows, value: String(result.navigation_flows?.length ?? 0), hint: "" },
  ];

  return (
    <section className="summary-section panel panel-full">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{ui.summarySectionTitle}</h2>
          <p className="panel-description">{ui.summarySectionDescription}</p>
        </div>
      </div>
      <div className="summary-grid">
        {cards.map((card) => (
          <article className="summary-card" key={card.label}>
            <p className="summary-label">{card.label}</p>
            <p className="summary-value">{card.value}</p>
            {card.hint ? <p className="summary-hint">{card.hint}</p> : null}
          </article>
        ))}
      </div>
    </section>
  );
}
