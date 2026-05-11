import { useMemo } from "react";
import { DiscoveryResult } from "../api";
import { PanelShell } from "./PanelShell";

interface RawJsonPanelProps {
  result: DiscoveryResult;
  ui: {
    title: string;
    description: string;
    copy: string;
  };
}

export function RawJsonPanel({ result, ui }: RawJsonPanelProps) {
  const prettyJson = useMemo(() => JSON.stringify(result, null, 2), [result]);

  async function handleCopy() {
    await navigator.clipboard.writeText(prettyJson);
  }

  return (
    <PanelShell storageKey="panel:raw-json" title={ui.title} description={ui.description}>
      <div className="panel-actions">
        <button className="secondary-button" onClick={handleCopy} type="button">
          {ui.copy}
        </button>
      </div>
      <pre className="json-block">{prettyJson}</pre>
    </PanelShell>
  );
}
