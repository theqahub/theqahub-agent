import { DrawerEntity, DiscoveredForm, FormInput } from "../api";
import { PanelShell } from "./PanelShell";

interface FormsPanelProps {
  forms: DiscoveredForm[];
  inputs: FormInput[];
  ui: {
    title: string;
    description: string;
    empty: string;
    forms: string;
    inputs: string;
    method: string;
    visible: string;
    noAction: string;
    noInputNames: string;
    unknown?: string;
    visibleTrue?: string;
    visibleFalse?: string;
    formLabel?: string;
  };
  onSelect: (entity: DrawerEntity) => void;
}

export function FormsPanel({ forms, inputs, ui, onSelect }: FormsPanelProps) {
  function visibleLabel(value: boolean | undefined) {
    return value ?? true ? ui.visibleTrue ?? "true" : ui.visibleFalse ?? "false";
  }

  return (
    <PanelShell storageKey="panel:forms" title={ui.title} description={ui.description} count={forms.length}>
      <div className="split-metrics">
        <div className="metric-box">
          <span>{ui.forms}</span>
          <strong>{forms.length}</strong>
        </div>
        <div className="metric-box">
          <span>{ui.inputs}</span>
          <strong>{inputs.length}</strong>
        </div>
      </div>
      {forms.length === 0 ? (
        <p className="empty-state">{ui.empty}</p>
      ) : (
        <div className="stack-list">
          {forms.map((form, index) => (
            <article
              className="list-card interactive-card"
              key={`${form.action}-${index}`}
              onClick={() =>
                onSelect({
                  kind: "form",
                  title: form.action || `${ui.formLabel ?? "Form"} ${index + 1}`,
                  payload: form as unknown as Record<string, unknown>,
                  relatedApis: [],
                  relatedFlows: [],
                })
              }
            >
              <div className="card-heading-row">
                <h3 className="content-wrap">{form.action || ui.noAction}</h3>
                <div className="badge-row">
                  <span className="small-badge">{form.method || ui.unknown || "unknown"}</span>
                  <span className="small-badge">{visibleLabel(form.visible)}</span>
                </div>
              </div>
              <p>
                {ui.method}: {form.method || ui.unknown || "unknown"} · {ui.visible}: {visibleLabel(form.visible)}
              </p>
              <p className="muted content-wrap">{ui.inputs}: {(form.input_names ?? []).join(", ") || ui.noInputNames}</p>
            </article>
          ))}
        </div>
      )}
    </PanelShell>
  );
}
