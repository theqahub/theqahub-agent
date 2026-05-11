import { ConfidenceBar } from "./ConfidenceBar";
import { SemanticEntity, SemanticEntityType } from "../lib/semantic-workspace";

type DrawerMode = "peek" | "expanded";

interface EntityDrawerProps {
  entity: SemanticEntity | null;
  relatedEntities: SemanticEntity[];
  onClose: () => void;
  onSelectEntity: (entityId: string) => void;
  mode: DrawerMode;
  onModeChange: (mode: DrawerMode) => void;
  ui: {
    eyebrow: string;
    noSelection: string;
    empty: string;
    close: string;
    controls: {
      expand: string;
      collapse: string;
      close: string;
    };
    labels: {
      confidence: string;
      severity: string;
      category: string;
      whyItMatters: string;
      impact: string;
      evidence: string;
      recommendation: string;
      suggestedQaActions: string;
      related: string;
      journey: string;
      runtimeUsage: string;
      likelyRole: string;
      dependencyRole: string;
      riskProfile: string;
      fields: string;
      validationHints: string;
      accessibilityHints: string;
      authRelation: string;
      qaRelevance: string;
    };
    typeLabels: Record<SemanticEntityType, string>;
  };
}

function categoryBadge(entity: SemanticEntity) {
  const category = (entity.category ?? "").trim();
  if (!category) return null;
  if (entity.type === "form" && category.toLowerCase() === "form") return null;
  if (entity.type === "service" && category.toLowerCase() === "service") return null;
  if (entity.type === "api" && category.toLowerCase() === "api") return null;
  if (entity.type === "flow" && (category.toLowerCase() === "journey" || category.toLowerCase() === "flow")) return null;
  return category;
}

export function EntityDrawer({
  entity,
  relatedEntities,
  onClose,
  onSelectEntity,
  mode,
  onModeChange,
  ui,
}: EntityDrawerProps) {
  return (
    <aside className={`entity-drawer entity-drawer-${mode}`}>
      <div className="entity-drawer-header">
        <div>
          <p className="eyebrow">{ui.eyebrow}</p>
          <h2>{entity?.title ?? ui.noSelection}</h2>
        </div>
        <div className="drawer-actions">
          <button
            className="icon-toggle-button"
            onClick={() => onModeChange(mode === "peek" ? "expanded" : "peek")}
            title={mode === "peek" ? ui.controls.expand : ui.controls.collapse}
            aria-label={mode === "peek" ? ui.controls.expand : ui.controls.collapse}
            disabled={!entity}
            type="button"
          >
            {mode === "peek" ? "⤢" : "⤡"}
          </button>
          <button
            className="icon-toggle-button icon-toggle-close"
            onClick={onClose}
            title={ui.controls.close}
            aria-label={ui.controls.close}
            disabled={!entity}
            type="button"
          >
            ×
          </button>
        </div>
      </div>
      {entity ? (
        <div className="entity-drawer-content">
          <section className="detail-block entity-hero-block">
            <div className="entity-hero-meta">
              <span className="pill">{ui.typeLabels[entity.type]}</span>
              {entity.riskLevel ? <span className={`severity-badge severity-${entity.riskLevel}`}>{entity.riskLevel}</span> : null}
              {categoryBadge(entity) ? <span className="small-badge">{categoryBadge(entity)}</span> : null}
            </div>
            <p className="entity-summary">{entity.summary}</p>
            {typeof entity.confidence === "number" ? (
              <div className="confidence-block">
                <div className="detail-label-row">
                  <span>{ui.labels.confidence}</span>
                  <strong>{Math.round(entity.confidence * 100)}%</strong>
                </div>
                <ConfidenceBar value={entity.confidence} />
              </div>
            ) : null}
          </section>

          {renderSemanticBody(entity, ui)}

          <section className="detail-block">
            <h3>{ui.labels.related}</h3>
            {relatedEntities.length ? (
              <div className="relation-chip-grid">
                {relatedEntities.map((related) => (
                  <button
                    className="relation-chip"
                    key={related.id}
                    onClick={() => onSelectEntity(related.id)}
                    type="button"
                  >
                    <span className="relation-chip-type">{ui.typeLabels[related.type]}</span>
                    <strong>{related.title}</strong>
                  </button>
                ))}
              </div>
            ) : (
              <p className="empty-state">{ui.empty}</p>
            )}
          </section>
        </div>
      ) : (
        <div className="entity-drawer-content">
          <p className="empty-state">{ui.empty}</p>
        </div>
      )}
    </aside>
  );
}

function renderSemanticBody(
  entity: SemanticEntity,
  ui: EntityDrawerProps["ui"],
) {
  switch (entity.type) {
    case "finding":
      return <FindingDetail entity={entity} ui={ui} />;
    case "flow":
      return <FlowDetail entity={entity} ui={ui} />;
    case "api":
      return <ApiDetail entity={entity} ui={ui} />;
    case "service":
      return <ServiceDetail entity={entity} ui={ui} />;
    case "form":
      return <FormDetail entity={entity} ui={ui} />;
    case "runtime_signal":
    case "architecture_signal":
      return <SignalDetail entity={entity} ui={ui} />;
    default:
      return null;
  }
}

function FindingDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  return (
    <>
      <section className="detail-block">
        <div className="semantic-kv-grid">
          <MetaStat label={ui.labels.severity} value={entity.riskLevel} />
          <MetaStat label={ui.labels.category} value={entity.category ?? "-"} />
          <MetaStat label={ui.labels.qaRelevance} value={`${Math.round(entity.qaRelevance * 100)}%`} />
        </div>
      </section>
      <DetailSections entity={entity} />
      <section className="detail-block">
        <h3>{ui.labels.impact}</h3>
        <p className="content-wrap">{String(entity.metadata.impact ?? entity.summary)}</p>
      </section>
      <ActionBlock title={ui.labels.suggestedQaActions} actions={entity.suggestedActions} />
    </>
  );
}

function FlowDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  const steps = (entity.metadata.steps as Array<{ label: string; url: string }>) ?? [];
  const suggested = (entity.metadata.suggestedTests as string[]) ?? [];
  return (
    <>
      <section className="detail-block">
        <h3>{ui.labels.journey}</h3>
        <div className="journey-timeline">
          {steps.map((step, index) => (
            <div className="journey-step" key={`${entity.id}-${step.url}`}>
              <span className="journey-index">{index + 1}</span>
              <div>
                <strong>{step.label}</strong>
                <p className="muted content-wrap">{step.url}</p>
              </div>
            </div>
          ))}
        </div>
      </section>
      <section className="detail-block">
        <div className="semantic-kv-grid">
          <MetaStat label="Smoke" value={`${Math.round(Number(entity.metadata.smokeRelevance ?? 0) * 100)}%`} />
          <MetaStat label="Auth" value={`${Math.round(Number(entity.metadata.authRelevance ?? 0) * 100)}%`} />
          <MetaStat label="Regression" value={`${Math.round(Number(entity.metadata.regressionRelevance ?? 0) * 100)}%`} />
        </div>
      </section>
      <ActionBlock title={ui.labels.suggestedQaActions} actions={suggested.length ? suggested : entity.suggestedActions} />
    </>
  );
}

function ApiDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  const runtimeUsage = (entity.metadata.runtimeUsage as string[]) ?? [];
  return (
    <>
      <section className="detail-block">
        <div className="semantic-kv-grid">
          <MetaStat label="Method" value={String(entity.metadata.method ?? "GET")} />
          <MetaStat label="Domain" value={String(entity.metadata.domain ?? "-")} />
          <MetaStat label="Party" value={String(entity.metadata.party ?? "-")} />
          <MetaStat label={ui.labels.qaRelevance} value={`${Math.round(entity.qaRelevance * 100)}%`} />
        </div>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.likelyRole}</h3>
        <p>{String(entity.metadata.likelyRole ?? entity.summary)}</p>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.runtimeUsage}</h3>
        <ul className="plain-list">
          {runtimeUsage.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      </section>
      <ActionBlock title={ui.labels.suggestedQaActions} actions={entity.suggestedActions} />
    </>
  );
}

function ServiceDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  return (
    <>
      <section className="detail-block">
        <div className="semantic-kv-grid">
          <MetaStat label="Requests" value={String(entity.metadata.requestCount ?? 0)} />
          <MetaStat label="Failed" value={String(entity.metadata.failedCount ?? 0)} />
          <MetaStat label={ui.labels.qaRelevance} value={`${Math.round(entity.qaRelevance * 100)}%`} />
        </div>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.dependencyRole}</h3>
        <p>{String(entity.metadata.purpose ?? entity.summary)}</p>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.riskProfile}</h3>
        <p>{String(entity.metadata.failureImpact ?? entity.summary)}</p>
      </section>
      <ActionBlock title={ui.labels.suggestedQaActions} actions={entity.suggestedActions} />
    </>
  );
}

function FormDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  const fields = (entity.metadata.inputNames as string[]) ?? [];
  const validationHints = (entity.metadata.validationHints as string[]) ?? [];
  const accessibilityHints = (entity.metadata.accessibilityHints as string[]) ?? [];
  return (
    <>
      <section className="detail-block">
        <div className="semantic-kv-grid">
          <MetaStat label="Method" value={String(entity.metadata.method ?? "GET")} />
          <MetaStat label={ui.labels.authRelation} value={String(entity.metadata.authRelation ?? "public")} />
          <MetaStat label={ui.labels.qaRelevance} value={`${Math.round(entity.qaRelevance * 100)}%`} />
        </div>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.fields}</h3>
        <ul className="plain-list">
          {(fields.length ? fields : ["-"]).map((field) => (
            <li key={field}>{field}</li>
          ))}
        </ul>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.validationHints}</h3>
        <ul className="plain-list">
          {validationHints.map((hint) => (
            <li key={hint}>{hint}</li>
          ))}
        </ul>
      </section>
      <section className="detail-block">
        <h3>{ui.labels.accessibilityHints}</h3>
        <ul className="plain-list">
          {accessibilityHints.map((hint) => (
            <li key={hint}>{hint}</li>
          ))}
        </ul>
      </section>
      <ActionBlock title={ui.labels.suggestedQaActions} actions={entity.suggestedActions} />
    </>
  );
}

function SignalDetail({ entity, ui }: { entity: SemanticEntity; ui: EntityDrawerProps["ui"] }) {
  return (
    <>
      <DetailSections entity={entity} />
      <ActionBlock title={ui.labels.suggestedQaActions} actions={entity.suggestedActions} />
    </>
  );
}

function DetailSections({ entity }: { entity: SemanticEntity }) {
  return (
    <>
      {entity.sections.map((section) => (
        <section className="detail-block" key={`${entity.id}-${section.title}`}>
          <h3>{section.title}</h3>
          <ul className="plain-list">
            {section.items.map((item) => (
              <li className="content-wrap" key={item}>
                {item}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </>
  );
}

function ActionBlock({ title, actions }: { title: string; actions: string[] }) {
  if (!actions.length) return null;
  return (
    <section className="detail-block">
      <h3>{title}</h3>
      <ul className="plain-list">
        {actions.map((action) => (
          <li key={action}>{action}</li>
        ))}
      </ul>
    </section>
  );
}

function MetaStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="meta-stat">
      <span>{label}</span>
      <strong className="content-wrap">{value}</strong>
    </div>
  );
}
