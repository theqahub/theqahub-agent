import { DiscoveryResult } from "../api";

interface DeveloperToolsDrawerProps {
  open: boolean;
  onClose: () => void;
  result: DiscoveryResult;
  facts: Array<{ label: string; value: string }>;
  ui: {
    title: string;
    description: string;
    close: string;
    copy: string;
    rawJson: string;
    facts: string;
  };
}

export function DeveloperToolsDrawer({
  open,
  onClose,
  result,
  facts,
  ui,
}: DeveloperToolsDrawerProps) {
  if (!open) return null;

  const prettyJson = JSON.stringify(result, null, 2);

  async function handleCopy() {
    await navigator.clipboard.writeText(prettyJson);
  }

  return (
    <div className="developer-overlay" role="dialog" aria-modal="true">
      <div className="developer-backdrop" onClick={onClose} />
      <section className="developer-drawer panel">
        <div className="developer-header">
          <div>
            <h2>{ui.title}</h2>
            <p className="panel-description">{ui.description}</p>
          </div>
          <div className="hero-actions">
            <button className="secondary-button" onClick={handleCopy} type="button">
              {ui.copy}
            </button>
            <button className="secondary-button" onClick={onClose} type="button">
              {ui.close}
            </button>
          </div>
        </div>
        <div className="developer-grid">
          <section className="detail-block">
            <h3>{ui.facts}</h3>
            <div className="semantic-list">
              {facts.map((fact) => (
                <div className="semantic-row" key={fact.label}>
                  <span>{fact.label}</span>
                  <strong className="content-wrap">{fact.value}</strong>
                </div>
              ))}
            </div>
          </section>
          <section className="detail-block">
            <h3>{ui.rawJson}</h3>
            <pre className="json-block developer-json">{prettyJson}</pre>
          </section>
        </div>
      </section>
    </div>
  );
}
