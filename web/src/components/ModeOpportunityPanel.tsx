import { ModeOpportunity } from "../lib/semantic-workspace";

interface ModeOpportunityPanelProps {
  title: string;
  description: string;
  opportunities: ModeOpportunity[];
}

export function ModeOpportunityPanel({
  title,
  description,
  opportunities,
}: ModeOpportunityPanelProps) {
  return (
    <section className="panel panel-full opportunity-panel">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{title}</h2>
          <p className="panel-description">{description}</p>
        </div>
      </div>
      <div className="opportunity-grid">
        {opportunities.map((opportunity) => (
          <article className="list-card opportunity-card" key={opportunity.title}>
            <div className="card-heading-row">
              <h3>{opportunity.title}</h3>
              <span className="small-badge">{Math.round(opportunity.score * 100)}%</span>
            </div>
            <p>{opportunity.summary}</p>
            <div className="chips-row">
              {opportunity.tags.map((tag) => (
                <span className="tag-chip" key={`${opportunity.title}-${tag}`}>
                  {tag}
                </span>
              ))}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
