import { useEffect, useMemo, useState } from "react";
import { DiscoverCredentials, DiscoveryResult, DrawerEntity, runDiscovery } from "./api";
import { copy, Language } from "./copy";
import { AdvancedTechnicalDiscoveryPanel } from "./components/AdvancedTechnicalDiscoveryPanel";
import { ApiCandidatesPanel } from "./components/ApiCandidatesPanel";
import { ArchitectureGraphPanel } from "./components/ArchitectureGraphPanel";
import { CriticalQaRisksPanel } from "./components/CriticalQaRisksPanel";
import { DeveloperToolsDrawer } from "./components/DeveloperToolsDrawer";
import { DiscoveryHealthPanel } from "./components/DiscoveryHealthPanel";
import { DiscoveryProgressPanel } from "./components/DiscoveryProgressPanel";
import { ExecutiveQaSummaryPanel } from "./components/ExecutiveQaSummaryPanel";
import { FindingsPanel } from "./components/FindingsPanel";
import { FormsPanel } from "./components/FormsPanel";
import { GeneratedTestsPanel } from "./components/GeneratedTestsPanel";
import { ModeOpportunityPanel } from "./components/ModeOpportunityPanel";
import { ModeSwitch } from "./components/ModeSwitch";
import { NavigationFlowsPanel } from "./components/NavigationFlowsPanel";
import { SemanticOverview } from "./components/SemanticOverview";
import { SuggestedTestSuitesPanel } from "./components/SuggestedTestSuitesPanel";
import { TestingStrategyPanel } from "./components/TestingStrategyPanel";
import { ThirdPartyPanel } from "./components/ThirdPartyPanel";
import { UrlScanForm } from "./components/UrlScanForm";
import { WhyInferredPanel } from "./components/WhyInferredPanel";
import { usePersistentState } from "./hooks/usePersistentState";
import {
  AnalysisMode,
  ApiFilter,
  ConsoleView,
  deriveInsights,
  getDefaultApiFilterForMode,
} from "./lib/discovery-insights";
import {
  GraphControlsState,
  GraphPreset,
  buildSemanticWorkspace,
} from "./lib/semantic-workspace";
import { buildQaReport } from "./lib/qa-report";

export default function App() {
  const [result, setResult] = useState<DiscoveryResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [language, setLanguage] = usePersistentState<Language>("ui:language", "es");
  const [analysisMode, setAnalysisMode] = usePersistentState<AnalysisMode>("ui:analysis-mode", "qa");
  const [consoleView, setConsoleView] = usePersistentState<ConsoleView>("ui:console-view", "overview");
  const [apiFilter, setApiFilter] = usePersistentState<ApiFilter>("ui:api-filter", "all");
  const [graphControls, setGraphControls] = usePersistentState<GraphControlsState>("ui:graph-controls", {
    pages: true,
    flows: true,
    apis: false,
    providers: false,
    telemetry: false,
    authBoundaries: false,
    forms: false,
  });
  const [developerOpen, setDeveloperOpen] = useState(false);
  const [selectedEntityId, setSelectedEntityId] = useState<string | null>(null);
  const [loadingProgress, setLoadingProgress] = useState(0);
  const [loadingStageIndex, setLoadingStageIndex] = useState(0);

  const ui = copy[language];
  const loadingStages = ui.loadingProgress.stages;

  const runtimeError = useMemo(() => {
    return result?.runtime_errors?.browser_runtime_error?.message ?? null;
  }, [result]);

  const insights = useMemo(() => {
    return result ? deriveInsights(result, analysisMode, apiFilter, language) : null;
  }, [result, analysisMode, apiFilter, language]);

  const workspace = useMemo(() => {
    return result && insights
      ? buildSemanticWorkspace(result, insights, analysisMode, language)
      : null;
  }, [result, insights, analysisMode, language]);
  const qaReport = useMemo(() => {
    return result && insights && workspace
      ? buildQaReport(result, insights, workspace, language)
      : null;
  }, [result, insights, workspace, language]);

  useEffect(() => {
    setApiFilter(getDefaultApiFilterForMode(analysisMode));
  }, [analysisMode, setApiFilter]);

  useEffect(() => {
    if (!workspace) return;
    const preset = workspace.modeConfig.defaultGraphPreset;
    setGraphControls(workspace.graphPresets[preset]);
  }, [analysisMode]);

  useEffect(() => {
    if (!loading) {
      setLoadingProgress(0);
      setLoadingStageIndex(0);
      return;
    }

    setLoadingProgress(8);
    setLoadingStageIndex(0);

    const interval = window.setInterval(() => {
      setLoadingProgress((current) => {
        const next = Math.min(current + 7, 92);
        const ratio = next / 100;
        const nextStage = Math.min(
          loadingStages.length - 1,
          Math.floor(ratio * loadingStages.length),
        );
        setLoadingStageIndex(nextStage);
        return next;
      });
    }, 850);

    return () => window.clearInterval(interval);
  }, [loading, loadingStages]);

  async function handleRunDiscovery(payload: {
    url: string;
    engine: "auto" | "playwright";
    credentials?: DiscoverCredentials;
    runTests: boolean;
  }) {
    setLoading(true);
    setError(null);
    setResult(null);
    setSelectedEntityId(null);
    setDeveloperOpen(false);
    try {
      const response = await runDiscovery({
        url: payload.url,
        engine: payload.engine,
        credentials: payload.credentials,
        run_tests: payload.runTests,
      });
      setResult(response);
      setSelectedEntityId(null);
    } catch (err) {
      const message = err instanceof Error ? err.message : ui.discoveryFailed;
      setError(message);
      setResult(null);
    } finally {
      setLoading(false);
    }
  }

  function handleExportJson() {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], {
      type: "application/json;charset=utf-8",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "browser-discovery-result.json";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  function handlePresetChange(preset: GraphPreset) {
    if (!workspace) return;
    setGraphControls(workspace.graphPresets[preset]);
  }

  function handleLegacySelect(entity: DrawerEntity) {
    if (!workspace) return;
    const payload = entity.payload;
    let resolvedId: string | null = null;

    if (entity.kind === "finding") {
      resolvedId = `finding:${String(payload.id ?? "")}`;
    } else if (entity.kind === "service") {
      resolvedId = `service:${entity.title}`;
    } else if (entity.kind === "flow") {
      resolvedId = `flow:${String(payload.id ?? "")}`;
    } else if (entity.kind === "api") {
      resolvedId = `api:${String(payload.method ?? "GET")}:${String(payload.url ?? entity.title)}`;
    } else if (entity.kind === "form") {
      resolvedId =
        workspace.forms.find(
          (form) =>
            String(form.metadata.action ?? form.title) === String(payload.action ?? entity.title)
            || form.title === entity.title,
        )?.id ?? null;
    }

    if (resolvedId && workspace.entityMap[resolvedId]) {
      setSelectedEntityId(resolvedId);
    }
  }

  return (
    <div className="app-shell">
      <header className="hero">
        <div>
          <p className="eyebrow">{ui.appEyebrow}</p>
          <h1>{ui.appTitle}</h1>
          <p className="hero-copy">{ui.appDescription}</p>
        </div>
        <div className="hero-actions">
          <div className="language-toggle" role="group" aria-label="language switcher">
            <button
              className={`toggle-button ${language === "es" ? "active" : ""}`}
              onClick={() => setLanguage("es")}
              type="button"
            >
              {ui.languageSpanish}
            </button>
            <button
              className={`toggle-button ${language === "en" ? "active" : ""}`}
              onClick={() => setLanguage("en")}
              type="button"
            >
              {ui.languageEnglish}
            </button>
          </div>
          {result ? (
            <>
              <button className="secondary-button" onClick={() => setDeveloperOpen(true)} type="button">
                {ui.developerTools.open}
              </button>
              <button className="secondary-button" onClick={handleExportJson} type="button">
                {ui.exportJson}
              </button>
            </>
          ) : null}
        </div>
      </header>

      <UrlScanForm onSubmit={handleRunDiscovery} loading={loading} ui={ui.form} />

      {loading ? <div className="status-banner">{ui.loading}</div> : null}
      {loading ? (
        <DiscoveryProgressPanel
          title={ui.loadingProgress.title}
          description={ui.loadingProgress.description}
          progressLabel={ui.loadingProgress.progressLabel}
          progress={loadingProgress}
          currentStage={loadingStages[loadingStageIndex] ?? loadingStages[0]}
          stages={loadingStages}
        />
      ) : null}
      {error ? <div className="status-banner error">{error}</div> : null}
      {!error && runtimeError ? <div className="status-banner warning">{runtimeError}</div> : null}

      {result && insights && workspace && qaReport ? (
        <>
          <div className="console-layout">
            <main className="dashboard-grid">
              <ModeSwitch
                mode={analysisMode}
                view={consoleView}
                onModeChange={setAnalysisMode}
                onViewChange={setConsoleView}
                showModes={consoleView !== "graph"}
                ui={ui.navigation}
              />

              {consoleView === "graph" ? (
                <ArchitectureGraphPanel
                  result={result}
                  workspace={workspace}
                  selectedEntityId={selectedEntityId}
                  controls={graphControls}
                  onControlsChange={setGraphControls}
                  onPresetChange={handlePresetChange}
                  onNodeSelect={(entityId) => {
                    setSelectedEntityId(entityId);
                  }}
                  language={language}
                  ui={{
                    graphTitle: ui.advanced.graphTitle,
                    graphDescription: ui.advanced.graphDescription,
                    controlsTitle: ui.advanced.graphControlsTitle,
                    presets: ui.advanced.graphPresets,
                    toggles: ui.advanced.graphToggles,
                  }}
                />
              ) : (
                <>
                  <ExecutiveQaSummaryPanel
                    summary={qaReport.executive}
                    language={language}
                    result={result}
                    discoveryUi={ui.discoverySummary}
                  />
                  <TestingStrategyPanel strategies={qaReport.strategies} language={language} />
                  <CriticalQaRisksPanel risks={qaReport.risks} language={language} />
                  <SuggestedTestSuitesPanel suites={qaReport.suites} language={language} />
                  <GeneratedTestsPanel
                    snippets={qaReport.snippets}
                    generatedSuite={result.generated_tests ?? null}
                    testRun={result.test_run ?? null}
                    language={language}
                  />
                  <WhyInferredPanel items={qaReport.whyInferred} language={language} />
                  <ModeOpportunityPanel
                    title={ui.narrative.opportunitiesTitle}
                    description={ui.narrative.opportunitiesDescription}
                    opportunities={workspace.opportunities}
                  />
                  <AdvancedTechnicalDiscoveryPanel language={language}>
                    <div className="advanced-primary-stack">
                      <FindingsPanel
                        findings={insights.prioritizedFindings}
                        ui={ui.panels.findings}
                        onSelect={handleLegacySelect}
                      />
                      <ApiCandidatesPanel
                        apiCandidates={insights.filteredApis}
                        filter={apiFilter}
                        onFilterChange={setApiFilter}
                        ui={ui.panels.api}
                        onSelect={handleLegacySelect}
                      />
                      <ThirdPartyPanel
                        services={insights.highlightedThirdParties}
                        ui={ui.panels.thirdParty}
                        onSelect={handleLegacySelect}
                      />
                    </div>
                    <div className="advanced-secondary-stack">
                      <NavigationFlowsPanel
                        flows={result?.navigation_flows ?? []}
                        ui={ui.panels.flows}
                        onSelect={handleLegacySelect}
                      />
                      <FormsPanel
                        forms={result?.forms ?? []}
                        inputs={result?.inputs ?? []}
                        ui={ui.panels.forms}
                        onSelect={handleLegacySelect}
                      />
                      <DiscoveryHealthPanel health={insights.discoveryHealth} ui={ui.advanced} />
                      <SemanticOverview
                        runtimeFacts={insights.runtimeFacts}
                        qaInsights={insights.qaInsights}
                        securityHints={insights.securityHints}
                        architectureSignals={insights.architectureSignals}
                        ui={ui.advanced}
                      />
                    </div>
                  </AdvancedTechnicalDiscoveryPanel>
                </>
              )}
            </main>
          </div>

          <DeveloperToolsDrawer
            open={developerOpen}
            onClose={() => setDeveloperOpen(false)}
            result={result}
            facts={workspace.developerFacts}
            ui={{
              title: ui.developerTools.title,
              description: ui.developerTools.description,
              close: ui.common.close,
              copy: ui.panels.rawJson.copy,
              rawJson: ui.developerTools.rawJson,
              facts: ui.developerTools.facts,
            }}
          />
        </>
      ) : null}
    </div>
  );
}
