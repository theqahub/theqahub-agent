import { useState } from "react";
import { DrawerEntity } from "../api";
import { ApiFilter, EnrichedApiCandidate } from "../lib/discovery-insights";
import { PanelShell } from "./PanelShell";
import { TruncatedValue } from "./TruncatedValue";

interface ApiCandidatesPanelProps {
  apiCandidates: EnrichedApiCandidate[];
  filter: ApiFilter;
  onFilterChange: (filter: ApiFilter) => void;
  ui: {
    title: string;
    description: string;
    empty: string;
    status: string;
    noReason: string;
    filters?: Record<string, string>;
    badges?: {
      firstParty: string;
      thirdParty: string;
      qa: string;
    };
    showMore?: string;
    showLess?: string;
    unknown?: string;
    copy?: string;
    copyValue?: string;
  };
  onSelect: (entity: DrawerEntity) => void;
}

export function ApiCandidatesPanel({ apiCandidates, filter, onFilterChange, ui, onSelect }: ApiCandidatesPanelProps) {
  const [expanded, setExpanded] = useState(false);
  const visibleItems = expanded ? apiCandidates : apiCandidates.slice(0, 5);
  const filters: ApiFilter[] = ["all", "first_party", "auth", "third_party", "telemetry"];

  return (
    <PanelShell storageKey="panel:api-candidates" title={ui.title} description={ui.description} count={apiCandidates.length}>
      <div className="filters-row">
        {filters.map((item) => (
          <button
            key={item}
            className={`filter-chip ${filter === item ? "active" : ""}`}
            onClick={() => onFilterChange(item)}
            type="button"
          >
            {ui.filters?.[item] ?? item.replace("_", " ")}
          </button>
        ))}
      </div>
      {apiCandidates.length === 0 ? (
        <p className="empty-state">{ui.empty}</p>
      ) : (
        <>
          <div className="stack-list">
            {visibleItems.map((candidate) => (
              <article
                className="list-card interactive-card"
                key={`${candidate.method}-${candidate.url}`}
                onClick={() =>
                  onSelect({
                    kind: "api",
                    title: candidate.url,
                    payload: candidate as unknown as Record<string, unknown>,
                    relatedApis: [candidate],
                    relatedFlows: [],
                  })
                }
              >
                <div className="api-heading">
                  <div className="badge-row">
                    <span className="small-badge">{candidate.method ?? "GET"}</span>
                    <span className={`small-badge tone-${candidate.party === "first_party" ? "positive" : "warning"}`}>
                      {candidate.party === "first_party" ? ui.badges?.firstParty ?? "first-party" : ui.badges?.thirdParty ?? "third-party"}
                    </span>
                    <span className="small-badge">{candidate.api_category}</span>
                    <span className="small-badge">{ui.badges?.qa ?? "QA"} {candidate.qa_relevance_score.toFixed(2)}</span>
                  </div>
                  <TruncatedValue
                    value={candidate.url}
                    maxLength={84}
                    className="api-truncated"
                    copyLabel={ui.copy}
                    copyAriaLabel={ui.copyValue}
                  />
                </div>
                <p>
                  {ui.status}: {candidate.status ?? ui.unknown ?? "unknown"}
                </p>
                <p className="muted content-wrap">{candidate.reason ?? ui.noReason}</p>
              </article>
            ))}
          </div>
          {apiCandidates.length > 5 ? (
            <button className="text-button" onClick={() => setExpanded((value) => !value)} type="button">
              {expanded ? ui.showLess ?? "Show less" : `${ui.showMore ?? "Show more"} (${apiCandidates.length - 5})`}
            </button>
          ) : null}
        </>
      )}
    </PanelShell>
  );
}
