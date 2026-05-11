import "@xyflow/react/dist/style.css";

import { useMemo } from "react";
import { Background, Controls, MiniMap, ReactFlow } from "@xyflow/react";
import { DiscoveryResult } from "../api";
import {
  GraphControlsState,
  GraphPreset,
  GraphViewModel,
  SemanticWorkspace,
  buildGraphViewModel,
} from "../lib/semantic-workspace";
import { Language } from "../copy";

interface ArchitectureGraphPanelProps {
  result: DiscoveryResult;
  workspace: SemanticWorkspace;
  selectedEntityId: string | null;
  controls: GraphControlsState;
  onControlsChange: (controls: GraphControlsState) => void;
  onPresetChange: (preset: GraphPreset) => void;
  onNodeSelect: (entityId: string) => void;
  language: Language;
  ui: {
    graphTitle: string;
    graphDescription: string;
    controlsTitle: string;
    presets: Record<GraphPreset, string>;
    toggles: Record<keyof GraphControlsState, string>;
  };
}

export function ArchitectureGraphPanel({
  result,
  workspace,
  selectedEntityId,
  controls,
  onControlsChange,
  onPresetChange,
  onNodeSelect,
  language,
  ui,
}: ArchitectureGraphPanelProps) {
  const graph = useMemo<GraphViewModel>(
    () => buildGraphViewModel(workspace, result, controls, selectedEntityId, language),
    [workspace, result, controls, selectedEntityId, language],
  );

  return (
    <section className="panel panel-full graph-panel">
      <div className="panel-header panel-header-block">
        <div>
          <h2>{ui.graphTitle}</h2>
          <p className="panel-description">{ui.graphDescription}</p>
        </div>
      </div>

      <div className="graph-toolbar">
        <div className="toggle-group">
          {(["product", "flow", "qa", "runtime"] as GraphPreset[]).map((preset) => (
            <button
              className="filter-chip"
              key={preset}
              onClick={() => onPresetChange(preset)}
              type="button"
            >
              {ui.presets[preset]}
            </button>
          ))}
        </div>
        <div className="graph-control-grid">
          {(Object.keys(controls) as Array<keyof GraphControlsState>).map((key) => (
            <label className="graph-toggle" key={key}>
              <input
                checked={controls[key]}
                onChange={(event) =>
                  onControlsChange({
                    ...controls,
                    [key]: event.target.checked,
                  })
                }
                type="checkbox"
              />
              <span>{ui.toggles[key]}</span>
            </label>
          ))}
        </div>
      </div>

      <div className="graph-canvas">
        <ReactFlow
          fitView
          nodes={graph.nodes}
          edges={graph.edges}
          defaultEdgeOptions={{ type: "smoothstep" }}
          onNodeClick={(_, node) => {
            const entityId = graph.nodeEntityMap[node.id];
            if (entityId) onNodeSelect(entityId);
          }}
        >
          <MiniMap />
          <Controls />
          <Background gap={24} size={1} />
        </ReactFlow>
      </div>
    </section>
  );
}
