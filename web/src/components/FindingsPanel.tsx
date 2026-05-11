import { useState } from "react";
import { DrawerEntity, RiskFinding } from "../api";
import { PanelShell } from "./PanelShell";

interface FindingsPanelProps {
  findings: RiskFinding[];
  ui: {
    title: string;
    description: string;
    empty: string;
    nextStep: string;
    showMore?: string;
    showLess?: string;
    noDescription?: string;
  };
  onSelect: (entity: DrawerEntity) => void;
}

export function FindingsPanel({ findings, ui, onSelect }: FindingsPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const visibleFindings = expanded ? findings : findings.slice(0, 5);

  return (
    <PanelShell storageKey="panel:findings" title={ui.title} description={ui.description} count={findings.length}>
      {findings.length === 0 ? (
        <p className="empty-state">{ui.empty}</p>
      ) : (
        <>
          <div className="stack-list">
            {visibleFindings.map((finding) => (
              <article
                className="list-card interactive-card"
                key={finding.id}
                onClick={() =>
                  onSelect({
                    kind: "finding",
                    title: finding.title,
                    payload: finding as unknown as Record<string, unknown>,
                    relatedApis: [],
                    relatedFlows: [],
                  })
                }
              >
                <div className="finding-row">
                  <span className={`severity-badge severity-${finding.severity}`}>{finding.severity}</span>
                  {finding.occurrence_count ? <span className="small-badge">x{finding.occurrence_count}</span> : null}
                  <h3>{finding.title}</h3>
                </div>
                <p className="content-wrap">{finding.description ?? ui.noDescription ?? "No description."}</p>
                {finding.suggested_next_step ? <p className="muted content-wrap">{ui.nextStep}: {finding.suggested_next_step}</p> : null}
              </article>
            ))}
          </div>
          {findings.length > 5 ? (
            <button className="text-button" onClick={() => setExpanded((value) => !value)} type="button">
              {expanded ? ui.showLess ?? "Show less" : `${ui.showMore ?? "Show more"} (${findings.length - 5})`}
            </button>
          ) : null}
        </>
      )}
    </PanelShell>
  );
}
