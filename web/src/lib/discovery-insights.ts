import { Edge, Node } from "@xyflow/react";
import { copy, Language } from "../copy";
import {
  ApiCandidate,
  Clickable,
  DiscoveryResult,
  DrawerEntity,
  DrawerEntityKind,
  FormInput,
  NavigationFlow,
  RiskFinding,
  ThirdPartySummary,
} from "../api";

export type AnalysisMode = "qa" | "security" | "architecture" | "product";
export type ConsoleView = "overview" | "graph";
export type ApiFilter = "all" | "first_party" | "auth" | "third_party" | "telemetry";

export interface EnrichedApiCandidate extends ApiCandidate {
  api_category: "first_party_api" | "auth_api" | "telemetry_api" | "media_api" | "analytics_api" | "third_party_service" | "unknown_backend" | "asset_delivery";
  qa_relevance_score: number;
  party: "first_party" | "third_party" | "unknown";
  provider: string | null;
  auth_related: boolean;
}

export interface DiscoveryHealth {
  score: number;
  label: string;
  checks: Array<{ label: string; score: number }>;
}

export interface ModeSpotlight {
  title: string;
  description: string;
  highlightedSignals: string[];
  activeApiFilter: ApiFilter;
}

export interface SemanticSection {
  title: string;
  items: Array<{ label: string; value: string; tone?: "neutral" | "positive" | "warning" }>;
}

export interface ArchitectureSignal {
  label: string;
  value: string;
  detail: string;
}

export interface DerivedInsights {
  enrichedApis: EnrichedApiCandidate[];
  filteredApis: EnrichedApiCandidate[];
  prioritizedFindings: RiskFinding[];
  highlightedThirdParties: ThirdPartySummary[];
  runtimeFacts: SemanticSection;
  qaInsights: SemanticSection;
  securityHints: SemanticSection;
  architectureSignals: ArchitectureSignal[];
  discoveryHealth: DiscoveryHealth;
  modeSpotlight: ModeSpotlight;
  graphNodes: Node[];
  graphEdges: Edge[];
}

const TELEMETRY_HOST_TOKENS = ["google-analytics", "googletagmanager", "doubleclick", "youtube-nocookie", "youtube", "googlevideo", "ytimg"];
const AUTH_TOKENS = ["auth", "login", "signin", "sign-in", "session", "token", "dashboard", "account", "academy", "academia", "profile"];
const TELEMETRY_TOKENS = ["collect", "stats", "qoe", "playback", "log_event", "generate_204", "telemetry", "beacon", "tracking", "pixel"];

export function deriveInsights(
  result: DiscoveryResult,
  mode: AnalysisMode,
  apiFilter: ApiFilter,
  language: Language,
): DerivedInsights {
  const ui = copy[language];
  const enrichedApis = enrichApiCandidates(result);
  const filteredApis = filterAndSortApis(enrichedApis, apiFilter, mode);
  const prioritizedFindings = prioritizeFindings(result.risk_findings ?? [], mode);
  const highlightedThirdParties = prioritizeThirdParties(result.network_capture?.third_party_summary ?? [], mode);
  const graph = buildArchitectureGraph(result, enrichedApis, language);

  return {
    enrichedApis,
    filteredApis,
    prioritizedFindings,
    highlightedThirdParties,
    runtimeFacts: buildRuntimeFacts(result, language),
    qaInsights: buildQaInsights(result, enrichedApis, language),
    securityHints: buildSecurityHints(result, enrichedApis, language),
    architectureSignals: buildArchitectureSignals(result, enrichedApis, language),
    discoveryHealth: buildDiscoveryHealth(result, enrichedApis, language),
    modeSpotlight: buildModeSpotlight(mode, language),
    graphNodes: graph.nodes,
    graphEdges: graph.edges,
  };
}

export function getDefaultApiFilterForMode(mode: AnalysisMode): ApiFilter {
  return buildModeSpotlight(mode, "en").activeApiFilter;
}

export function buildDrawerEntity(
  kind: DrawerEntityKind,
  entity: Record<string, unknown>,
  result: DiscoveryResult,
): DrawerEntity {
  const relatedApis = (result.structured_evidence?.api_candidates ?? []).filter((api) => {
    const url = String(api.url ?? "");
    const entityUrl = String(entity.url ?? entity.value ?? entity.provider ?? "");
    return entityUrl && url.includes(entityUrl);
  });

  const relatedFlows = (result.navigation_flows ?? []).filter((flow) => {
    const target = String(entity.url ?? entity.value ?? entity.provider ?? "").toLowerCase();
    return flow.steps.some((step) => step.url.toLowerCase().includes(target)) || flow.evidence?.some((value) => String(value).toLowerCase().includes(target));
  });

  return {
    kind,
    title: String(entity.title ?? entity.name ?? entity.provider ?? entity.url ?? entity.action ?? "Entity detail"),
    payload: entity,
    relatedApis,
    relatedFlows,
  };
}

function enrichApiCandidates(result: DiscoveryResult): EnrichedApiCandidate[] {
  const targetUrl = result.target?.final_url ?? result.target?.url ?? result.url ?? "";
  const targetRoot = rootDomain(targetUrl);

  return (result.structured_evidence?.api_candidates ?? []).map((candidate) => {
    const url = candidate.url ?? "";
    const lowerUrl = url.toLowerCase();
    const domain = safeHost(url);
    const party = !domain ? "unknown" : rootDomain(domain) === targetRoot ? "first_party" : "third_party";
    const provider = resolveProvider(domain);
    const authRelated = AUTH_TOKENS.some((token) => lowerUrl.includes(token));

    let api_category: EnrichedApiCandidate["api_category"] = "unknown_backend";
    let score = 0.4;

    if (lowerUrl.includes("/api/")) score += 0.25;
    if (party === "first_party") score += 0.25;
    if ((candidate.method ?? "").toUpperCase() !== "GET") score += 0.05;
    if (authRelated) score += 0.18;
    if ((candidate.reason ?? "").toLowerCase().includes("fetch/xhr")) score += 0.08;
    if (lowerUrl.includes("dashboard") || lowerUrl.includes("admin")) score += 0.1;
    if ((candidate.status ?? 0) >= 200 && (candidate.status ?? 0) < 300) score += 0.04;

    if (party === "first_party") {
      api_category = authRelated ? "auth_api" : "first_party_api";
    }

    if (party === "third_party") {
      if (provider && ["Google Analytics", "Google Tag Manager", "Google Ads / DoubleClick"].includes(provider)) {
        api_category = "analytics_api";
        score -= 0.35;
      } else if (provider === "YouTube Embed" && TELEMETRY_TOKENS.some((token) => lowerUrl.includes(token))) {
        api_category = "telemetry_api";
        score -= 0.38;
      } else if (provider === "YouTube Embed") {
        api_category = "media_api";
        score -= 0.24;
      } else if (provider === "Google Fonts") {
        api_category = "asset_delivery";
        score -= 0.42;
      } else {
        api_category = "third_party_service";
        score -= 0.18;
      }
    }

    if (TELEMETRY_TOKENS.some((token) => lowerUrl.includes(token))) {
      api_category = provider === "YouTube Embed" ? "telemetry_api" : api_category === "first_party_api" ? "first_party_api" : "telemetry_api";
      score -= 0.25;
    }

    if (lowerUrl.includes(".jpg") || lowerUrl.includes(".png") || lowerUrl.includes(".webp")) {
      api_category = "asset_delivery";
      score -= 0.25;
    }

    score = clamp(score, 0.02, 0.98);

    return {
      ...candidate,
      api_category,
      qa_relevance_score: Number(score.toFixed(2)),
      party,
      provider,
      auth_related: authRelated,
    };
  });
}

function filterAndSortApis(items: EnrichedApiCandidate[], filter: ApiFilter, mode: AnalysisMode) {
  const filtered = items.filter((item) => {
    if (filter === "all") return true;
    if (filter === "first_party") return item.party === "first_party";
    if (filter === "auth") return item.api_category === "auth_api";
    if (filter === "third_party") return item.party === "third_party" && item.api_category !== "telemetry_api" && item.api_category !== "analytics_api";
    if (filter === "telemetry") return item.api_category === "telemetry_api" || item.api_category === "analytics_api";
    return true;
  });

  return [...filtered].sort((left, right) => {
    const categoryDelta = categoryRank(mode, left.api_category) - categoryRank(mode, right.api_category);
    if (categoryDelta !== 0) return categoryDelta;
    return right.qa_relevance_score - left.qa_relevance_score;
  });
}

function categoryRank(mode: AnalysisMode, category: EnrichedApiCandidate["api_category"]) {
  const base = {
    first_party_api: 0,
    auth_api: 1,
    unknown_backend: 2,
    third_party_service: 3,
    media_api: 4,
    analytics_api: 5,
    telemetry_api: 6,
    asset_delivery: 7,
  };

  if (mode === "security") {
    return {
      auth_api: 0,
      first_party_api: 1,
      unknown_backend: 2,
      third_party_service: 3,
      analytics_api: 4,
      telemetry_api: 5,
      media_api: 6,
      asset_delivery: 7,
    }[category];
  }

  if (mode === "architecture") {
    return {
      first_party_api: 0,
      unknown_backend: 1,
      third_party_service: 2,
      auth_api: 3,
      media_api: 4,
      analytics_api: 5,
      telemetry_api: 6,
      asset_delivery: 7,
    }[category];
  }

  return base[category];
}

function prioritizeFindings(findings: RiskFinding[], mode: AnalysisMode) {
  return [...findings].sort((left, right) => {
    const severityDelta = severityRank(right.severity) - severityRank(left.severity);
    if (severityDelta !== 0) return severityDelta;
    if (mode === "security") {
      const securityDelta = relevanceBoost(right, "auth", "security") - relevanceBoost(left, "auth", "security");
      if (securityDelta !== 0) return securityDelta;
    }
    return (right.occurrence_count ?? 1) - (left.occurrence_count ?? 1);
  });
}

function prioritizeThirdParties(services: ThirdPartySummary[], mode: AnalysisMode) {
  return [...services].sort((left, right) => {
    const leftWeight = thirdPartyWeight(left, mode);
    const rightWeight = thirdPartyWeight(right, mode);
    if (leftWeight !== rightWeight) return rightWeight - leftWeight;
    return right.request_count - left.request_count;
  });
}

function buildRuntimeFacts(result: DiscoveryResult, language: Language): SemanticSection {
  const ui = copy[language].advanced;
  return {
    title: ui.semanticTitles.runtimeFacts,
    items: [
      { label: ui.semanticLabels.renderedDom, value: `${result.runtime_discovery?.rendering_signals?.length ?? 0} ${ui.architectureValues.signals}`, tone: "positive" },
      { label: ui.semanticLabels.networkRequests, value: String(result.network_capture?.requests?.length ?? result.network_requests?.length ?? 0) },
      { label: ui.semanticLabels.visibleLinks, value: String(result.internal_links?.length ?? 0) },
      { label: ui.semanticLabels.visibleForms, value: String(result.forms?.length ?? 0) },
      { label: ui.semanticLabels.storageKeys, value: String(result.structured_evidence?.storage_keys?.length ?? 0) },
      { label: ui.semanticLabels.redirects, value: String(result.redirects?.length ?? 0) },
    ],
  };
}

function buildQaInsights(result: DiscoveryResult, apis: EnrichedApiCandidate[], language: Language): SemanticSection {
  const ui = copy[language];
  const firstPartyApis = apis.filter((item) => item.api_category === "first_party_api" || item.api_category === "auth_api");
  const authFinding = result.inferences?.auth_model?.value ?? ui.common.unknown;

  return {
    title: ui.advanced.semanticTitles.qaInsights,
    items: [
      { label: ui.advanced.semanticLabels.flowsInferred, value: String(result.navigation_flows?.length ?? 0), tone: "positive" },
      { label: ui.advanced.semanticLabels.qaRelevantApis, value: String(firstPartyApis.length), tone: firstPartyApis.length ? "positive" : "neutral" },
      { label: ui.advanced.semanticLabels.formsToReview, value: String(result.forms?.length ?? 0) },
      { label: ui.advanced.semanticLabels.authSurface, value: authFinding || ui.common.unknown, tone: authFinding ? "warning" : "neutral" },
      { label: ui.advanced.semanticLabels.topFindings, value: String(result.risk_findings?.length ?? 0) },
    ],
  };
}

function buildSecurityHints(result: DiscoveryResult, apis: EnrichedApiCandidate[], language: Language): SemanticSection {
  const ui = copy[language];
  const authApis = apis.filter((item) => item.api_category === "auth_api");
  const thirdPartyCount = result.network_capture?.third_party_summary?.length ?? 0;
  const storageKeys = result.structured_evidence?.storage_keys ?? [];

  return {
    title: ui.advanced.semanticTitles.securityHints,
    items: [
      { label: ui.advanced.semanticLabels.authApis, value: String(authApis.length), tone: authApis.length ? "warning" : "neutral" },
      { label: ui.advanced.semanticLabels.thirdPartyProviders, value: String(thirdPartyCount) },
      { label: ui.advanced.semanticLabels.cookiesObserved, value: String(result.cookies?.length ?? 0) },
      { label: ui.advanced.semanticLabels.storagePersistence, value: String(storageKeys.length), tone: storageKeys.length ? "warning" : "neutral" },
      { label: ui.advanced.semanticLabels.runtimeErrors, value: result.runtime_errors?.browser_runtime_error ? ui.common.present : ui.common.none },
    ],
  };
}

function buildArchitectureSignals(result: DiscoveryResult, apis: EnrichedApiCandidate[], language: Language): ArchitectureSignal[] {
  const ui = copy[language];
  const providers = result.network_capture?.third_party_summary?.map((item) => item.provider) ?? [];
  return [
    {
      label: ui.advanced.semanticLabels.frontendFramework,
      value: result.inferences?.frontend_framework?.value ?? ui.common.unknown,
      detail: `${ui.advanced.architectureValues.confidence} ${result.inferences?.frontend_framework?.confidence?.toFixed(2) ?? "0.00"}`,
    },
    {
      label: ui.advanced.semanticLabels.renderingModel,
      value: result.target?.reachable ? ui.advanced.architectureValues.jsRuntimeVisible : ui.advanced.architectureValues.runtimeUnavailable,
      detail: `${result.runtime_discovery?.rendering_signals?.length ?? 0} ${ui.advanced.architectureValues.renderingSignalsCaptured}`,
    },
    {
      label: ui.advanced.semanticLabels.dependencyMap,
      value: `${providers.length} ${ui.advanced.architectureValues.externalProviders}`,
      detail: providers.slice(0, 4).join(", ") || ui.advanced.architectureValues.noThirdPartyProviders,
    },
    {
      label: ui.advanced.semanticLabels.apiTopology,
      value: `${apis.filter((item) => item.party === "first_party").length} ${ui.advanced.architectureValues.firstPartyCandidates}`,
      detail: `${apis.filter((item) => item.party === "third_party").length} ${ui.advanced.architectureValues.thirdPartyEndpointsObserved}`,
    },
  ];
}

function buildDiscoveryHealth(result: DiscoveryResult, apis: EnrichedApiCandidate[], language: Language): DiscoveryHealth {
  const ui = copy[language];
  const checks = [
    { label: ui.advanced.healthChecks.runtimeVisibility, score: result.target?.reachable ? 1 : 0.1 },
    { label: ui.advanced.healthChecks.jsRendered, score: (result.runtime_discovery?.rendering_signals?.length ?? 0) > 0 ? 1 : 0.2 },
    { label: ui.advanced.healthChecks.flowsDiscovered, score: clamp((result.navigation_flows?.length ?? 0) / 6, 0.15, 1) },
    { label: ui.advanced.healthChecks.formsDiscovered, score: (result.forms?.length ?? 0) > 0 ? 0.85 : 0.35 },
    { label: ui.advanced.healthChecks.apisDiscovered, score: clamp(apis.filter((item) => item.party === "first_party").length / 5, 0.12, 1) },
    { label: ui.advanced.healthChecks.failureNoise, score: clamp(1 - ((result.network_capture?.failed_requests?.length ?? 0) / 20), 0.1, 1) },
  ];
  const score = Number((checks.reduce((sum, item) => sum + item.score, 0) / checks.length).toFixed(2));
  const label =
    score >= 0.8
      ? ui.advanced.healthLabels.strong
      : score >= 0.6
        ? ui.advanced.healthLabels.healthy
        : score >= 0.4
          ? ui.advanced.healthLabels.partial
          : ui.advanced.healthLabels.limited;
  return { score, label, checks };
}

function buildModeSpotlight(mode: AnalysisMode, language: Language): ModeSpotlight {
  const ui = copy[language].advanced.modeSpotlight;
  if (mode === "security") {
    return {
      title: ui.security.title,
      description: ui.security.description,
      highlightedSignals: [...ui.security.signals],
      activeApiFilter: "auth",
    };
  }
  if (mode === "architecture") {
    return {
      title: ui.architecture.title,
      description: ui.architecture.description,
      highlightedSignals: [...ui.architecture.signals],
      activeApiFilter: "third_party",
    };
  }
  if (mode === "product") {
    return {
      title: ui.product.title,
      description: ui.product.description,
      highlightedSignals: [...ui.product.signals],
      activeApiFilter: "all",
    };
  }
  return {
    title: ui.qa.title,
    description: ui.qa.description,
    highlightedSignals: [...ui.qa.signals],
    activeApiFilter: "first_party",
  };
}

function buildArchitectureGraph(result: DiscoveryResult, apis: EnrichedApiCandidate[], language: Language) {
  const ui = copy[language].advanced.graphLabels;
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  const addNode = (node: Node) => {
    if (!nodes.some((item) => item.id === node.id)) nodes.push(node);
  };
  const addEdge = (edge: Edge) => {
    if (!edges.some((item) => item.id === edge.id)) edges.push(edge);
  };

  const homeId = "page:home";
  addNode({
    id: homeId,
    type: "default",
    position: { x: 0, y: 0 },
    data: { label: result.target?.final_url ?? result.target?.url ?? ui.home },
    className: "graph-node graph-node-page",
  });

  (result.navigation_flows ?? []).slice(0, 8).forEach((flow, flowIndex) => {
    const flowId = `flow:${flow.id}`;
    addNode({
      id: flowId,
      position: { x: 220, y: flowIndex * 110 },
      data: { label: flow.name },
      className: "graph-node graph-node-flow",
    });
    addEdge({ id: `${homeId}-${flowId}`, source: homeId, target: flowId, label: ui.navigatesTo, animated: false });

    flow.steps.slice(0, 4).forEach((step, stepIndex) => {
      const stepId = `page:${flow.id}:${stepIndex}`;
      addNode({
        id: stepId,
        position: { x: 470, y: flowIndex * 110 + stepIndex * 36 },
        data: { label: step.label },
        className: "graph-node graph-node-page",
      });
      addEdge({ id: `${flowId}-${stepId}`, source: flowId, target: stepId, label: ui.step });
    });
  });

  apis.slice(0, 10).forEach((api, index) => {
    const apiId = `api:${index}`;
    addNode({
      id: apiId,
      position: { x: 760, y: index * 80 },
      data: { label: `${api.method ?? "GET"} ${shortLabel(api.url, 44)}` },
      className: `graph-node ${api.party === "first_party" ? "graph-node-api" : "graph-node-external"}`,
    });
    addEdge({
      id: `${homeId}-${apiId}`,
      source: homeId,
      target: apiId,
      label: api.party === "first_party" ? ui.callsApi : ui.dependsOn,
      animated: api.api_category === "auth_api",
    });
  });

  (result.network_capture?.third_party_summary ?? []).slice(0, 8).forEach((service, index) => {
    const serviceId = `service:${service.provider}`;
    addNode({
      id: serviceId,
      position: { x: 1060, y: index * 90 },
      data: { label: service.provider },
      className: "graph-node graph-node-service",
    });
    addEdge({ id: `${homeId}-${serviceId}`, source: homeId, target: serviceId, label: ui.embeds });
  });

  if ((result.inferences?.auth_model?.value ?? "").includes("auth")) {
    const authId = "boundary:auth";
    addNode({
      id: authId,
      position: { x: 220, y: 940 },
      data: { label: ui.authBoundary },
      className: "graph-node graph-node-auth",
    });
    addEdge({ id: `${homeId}-${authId}`, source: homeId, target: authId, label: ui.authenticatesTo, animated: true });
  }

  (result.forms ?? []).slice(0, 4).forEach((form, index) => {
    const formId = `form:${index}`;
    addNode({
      id: formId,
      position: { x: 540, y: 940 + index * 80 },
      data: { label: form.action ? shortLabel(form.action, 32) : `${ui.form} ${index + 1}` },
      className: "graph-node graph-node-form",
    });
    addEdge({ id: `${homeId}-${formId}`, source: homeId, target: formId, label: ui.containsForm });
  });

  return { nodes, edges };
}

function thirdPartyWeight(service: ThirdPartySummary, mode: AnalysisMode) {
  const provider = service.provider.toLowerCase();
  let weight = service.request_count + service.failed_count * 2;
  if (mode === "security" && AUTH_TOKENS.some((token) => provider.includes(token))) weight += 4;
  if (provider.includes("analytics")) weight -= mode === "qa" ? 2 : 0;
  return weight;
}

function relevanceBoost(finding: RiskFinding, ...tokens: string[]) {
  const blob = `${finding.title} ${finding.description ?? ""}`.toLowerCase();
  return tokens.some((token) => blob.includes(token)) ? 1 : 0;
}

function severityRank(severity: string) {
  return { critical: 5, high: 4, medium: 3, low: 2, info: 1 }[severity] ?? 0;
}

function resolveProvider(domain?: string | null) {
  const value = (domain ?? "").toLowerCase();
  if (!value) return null;
  if (value.includes("google-analytics")) return "Google Analytics";
  if (value.includes("googletagmanager")) return "Google Tag Manager";
  if (value.includes("doubleclick")) return "Google Ads / DoubleClick";
  if (value.includes("youtube") || value.includes("googlevideo") || value.includes("ytimg")) return "YouTube Embed";
  if (value.includes("fonts.googleapis") || value.includes("fonts.gstatic")) return "Google Fonts";
  if (value.includes("maps.googleapis") || value.includes("maps.gstatic")) return "Google Maps";
  return domain ?? null;
}

function rootDomain(urlOrHost: string) {
  const host = safeHost(urlOrHost);
  const parts = host.split(".").filter(Boolean);
  return parts.slice(-2).join(".");
}

function safeHost(urlOrHost: string) {
  try {
    return new URL(urlOrHost).host.toLowerCase();
  } catch {
    return urlOrHost.toLowerCase().replace(/^https?:\/\//, "").split("/")[0];
  }
}

function shortLabel(value: string, max: number) {
  return value.length > max ? `${value.slice(0, max - 1)}…` : value;
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}
