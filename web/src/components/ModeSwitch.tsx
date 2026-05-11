import { AnalysisMode, ConsoleView } from "../lib/discovery-insights";

interface ModeSwitchProps {
  mode: AnalysisMode;
  view: ConsoleView;
  onModeChange: (mode: AnalysisMode) => void;
  onViewChange: (view: ConsoleView) => void;
  showModes?: boolean;
  ui: {
    overview: string;
    graph: string;
    modes: Record<AnalysisMode, string>;
    modeDescriptions: Record<AnalysisMode, string>;
  };
}

export function ModeSwitch({ mode, view, onModeChange, onViewChange, showModes = true, ui }: ModeSwitchProps) {
  return (
    <section className="control-bar panel-full">
      <div className="mode-column">
        {showModes ? (
          <>
            <div className="toggle-group">
              {(["qa", "security", "architecture", "product"] as AnalysisMode[]).map((item) => (
                <button
                  key={item}
                  className={`toggle-button large ${mode === item ? "active" : ""}`}
                  onClick={() => onModeChange(item)}
                  type="button"
                >
                  {ui.modes[item]}
                </button>
              ))}
            </div>
            <p className="mode-helper">{ui.modeDescriptions[mode]}</p>
          </>
        ) : (
          <div className="mode-column-placeholder" aria-hidden="true" />
        )}
      </div>
      <div className="toggle-group">
        {(["overview", "graph"] as ConsoleView[]).map((item) => (
          <button
            key={item}
            className={`toggle-button large ${view === item ? "active" : ""}`}
            onClick={() => onViewChange(item)}
            type="button"
          >
            {item === "overview" ? ui.overview : ui.graph}
          </button>
        ))}
      </div>
    </section>
  );
}
