import { useState } from "react";
import { DrawerEntity, ThirdPartySummary } from "../api";
import { PanelShell } from "./PanelShell";

interface ThirdPartyPanelProps {
  services: ThirdPartySummary[];
  ui: {
    title: string;
    description: string;
    empty: string;
    requests: string;
    failed: string;
    domains: string;
    resourceTypes: string;
    requestBadge?: string;
    failedBadge?: string;
    showMore?: string;
    showLess?: string;
  };
  onSelect: (entity: DrawerEntity) => void;
}

export function ThirdPartyPanel({ services, ui, onSelect }: ThirdPartyPanelProps) {
  const [expandedService, setExpandedService] = useState<string | null>(null);

  return (
    <PanelShell storageKey="panel:third-party" title={ui.title} description={ui.description} count={services.length}>
      {services.length === 0 ? (
        <p className="empty-state">{ui.empty}</p>
      ) : (
        <div className="stack-list">
          {services.slice(0, 5).map((service) => {
            const showAllDomains = expandedService === service.provider;
            const domains = service.domains ?? [];
            const visibleDomains = showAllDomains ? domains : domains.slice(0, 5);
            return (
              <article
                className="list-card interactive-card"
                key={service.provider}
                onClick={() =>
                  onSelect({
                    kind: "service",
                    title: service.provider,
                    payload: service as unknown as Record<string, unknown>,
                    relatedApis: [],
                    relatedFlows: [],
                  })
                }
              >
                <div className="card-heading-row">
                  <h3>{service.provider}</h3>
                  <div className="badge-row">
                    <span className="small-badge">{service.request_count} {ui.requestBadge ?? "req"}</span>
                    <span className="small-badge">{service.failed_count} {ui.failedBadge ?? "failed"}</span>
                  </div>
                </div>
                <p>
                  {ui.requests}: {service.request_count} · {ui.failed}: {service.failed_count}
                </p>
                <div className="inline-list">
                  <span className="muted">{ui.domains}:</span>
                  <div className="chips-row">
                    {visibleDomains.map((domain) => (
                      <span className="tag-chip" key={domain} title={domain}>
                        {domain}
                      </span>
                    ))}
                  </div>
                </div>
                {domains.length > 5 ? (
                  <button
                    className="text-button"
                    onClick={(event) => {
                      event.stopPropagation();
                      setExpandedService((value) => (value === service.provider ? null : service.provider));
                    }}
                    type="button"
                  >
                    {showAllDomains ? ui.showLess ?? "Show less" : `${ui.showMore ?? "Show more"} (${domains.length - 5})`}
                  </button>
                ) : null}
                <p className="muted content-wrap service-resource-types">{ui.resourceTypes}: {(service.resource_types ?? []).join(", ") || "-"}</p>
              </article>
            );
          })}
        </div>
      )}
    </PanelShell>
  );
}
