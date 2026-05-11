import { useState } from "react";
import { DrawerEntity, NavigationFlow } from "../api";
import { PanelShell } from "./PanelShell";
import { ConfidenceBar } from "./ConfidenceBar";
import { TruncatedValue } from "./TruncatedValue";

interface NavigationFlowsPanelProps {
  flows: NavigationFlow[];
  ui: {
    title: string;
    description: string;
    empty: string;
    confidence: string;
    suggestedTests: string;
    none: string;
    showMore?: string;
    showLess?: string;
    copy?: string;
    copyValue?: string;
  };
  onSelect: (entity: DrawerEntity) => void;
}

export function NavigationFlowsPanel({ flows, ui, onSelect }: NavigationFlowsPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const visibleFlows = expanded ? flows : flows.slice(0, 5);

  return (
    <PanelShell storageKey="panel:flows" title={ui.title} description={ui.description} count={flows.length}>
      {flows.length === 0 ? (
        <p className="empty-state">{ui.empty}</p>
      ) : (
        <>
          <div className="stack-list">
            {visibleFlows.map((flow) => (
              <article
                className="list-card interactive-card"
                key={flow.id}
                onClick={() =>
                  onSelect({
                    kind: "flow",
                    title: flow.name,
                    payload: flow as unknown as Record<string, unknown>,
                    relatedApis: [],
                    relatedFlows: [],
                  })
                }
              >
                <div className="finding-row">
                  <h3>{flow.name}</h3>
                  <span className="pill">{flow.type}</span>
                </div>
                <p className="muted">{ui.confidence}</p>
                <ConfidenceBar value={flow.confidence} />
                <ol className="steps-list">
                  {flow.steps.slice(0, 4).map((step) => (
                    <li className="step-item" key={`${flow.id}-${step.url}`}>
                      <span className="step-label">{step.label}</span>
                      <TruncatedValue
                        value={step.url}
                        maxLength={54}
                        className="step-truncated"
                        copyLabel={ui.copy}
                        copyAriaLabel={ui.copyValue}
                      />
                    </li>
                  ))}
                </ol>
                <p className="muted content-wrap">{ui.suggestedTests}: {(flow.suggested_test_types ?? []).join(", ") || ui.none}</p>
              </article>
            ))}
          </div>
          {flows.length > 5 ? (
            <button className="text-button" onClick={() => setExpanded((value) => !value)} type="button">
              {expanded ? ui.showLess ?? "Show less" : `${ui.showMore ?? "Show more"} (${flows.length - 5})`}
            </button>
          ) : null}
        </>
      )}
    </PanelShell>
  );
}
