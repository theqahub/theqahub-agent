import { Edge, Node } from "@xyflow/react";
import {
  ApiCandidate,
  DiscoveredForm,
  DiscoveryResult,
  NavigationFlow,
  RiskFinding,
  ThirdPartySummary,
} from "../api";
import { copy, Language } from "../copy";
import {
  AnalysisMode,
  DerivedInsights,
  EnrichedApiCandidate,
} from "./discovery-insights";

export type SemanticEntityType =
  | "finding"
  | "api"
  | "flow"
  | "service"
  | "form"
  | "runtime_signal"
  | "architecture_signal";

export type RiskLevel = "info" | "low" | "medium" | "high" | "critical";

export interface EntityRelation {
  targetId: string;
  type: string;
  label: string;
}

export interface DetailSection {
  title: string;
  items: string[];
}

export interface SemanticEntity {
  id: string;
  type: SemanticEntityType;
  title: string;
  summary: string;
  confidence?: number;
  tags: string[];
  relations: EntityRelation[];
  metadata: Record<string, unknown>;
  qaRelevance: number;
  riskLevel: RiskLevel;
  category?: string;
  sections: DetailSection[];
  suggestedActions: string[];
}

export interface NarrativeMetric {
  label: string;
  value: string;
}

export interface DiscoveryNarrative {
  eyebrow: string;
  title: string;
  summary: string;
  bullets: string[];
  opportunities: string[];
  metrics: NarrativeMetric[];
}

export interface ModeOpportunity {
  title: string;
  summary: string;
  score: number;
  tags: string[];
}

export interface GraphControlsState {
  pages: boolean;
  flows: boolean;
  apis: boolean;
  providers: boolean;
  telemetry: boolean;
  authBoundaries: boolean;
  forms: boolean;
}

export type GraphPreset = "product" | "flow" | "qa" | "runtime";

export interface GraphViewModel {
  nodes: Node[];
  edges: Edge[];
  nodeEntityMap: Record<string, string>;
}

export interface ModeWorkspaceConfig {
  heroPanels: string[];
  primaryPanels: string[];
  secondaryPanels: string[];
  defaultGraphPreset: GraphPreset;
}

export interface SemanticWorkspace {
  entities: SemanticEntity[];
  entityMap: Record<string, SemanticEntity>;
  findings: SemanticEntity[];
  apis: SemanticEntity[];
  flows: SemanticEntity[];
  services: SemanticEntity[];
  forms: SemanticEntity[];
  runtimeSignals: SemanticEntity[];
  architectureSignals: SemanticEntity[];
  narrative: DiscoveryNarrative;
  opportunities: ModeOpportunity[];
  modeConfig: ModeWorkspaceConfig;
  developerFacts: Array<{ label: string; value: string }>;
  graphPresets: Record<GraphPreset, GraphControlsState>;
}

export function buildSemanticWorkspace(
  result: DiscoveryResult,
  insights: DerivedInsights,
  mode: AnalysisMode,
  language: Language,
): SemanticWorkspace {
  const ui = copy[language];
  const findingEntities = insights.prioritizedFindings.map((finding) =>
    buildFindingEntity(finding, language),
  );
  const apiEntities = insights.enrichedApis.map((api) => buildApiEntity(api, language));
  const flowEntities = (result.navigation_flows ?? []).map((flow) =>
    buildFlowEntity(flow, language),
  );
  const serviceEntities = (result.network_capture?.third_party_summary ?? []).map((service) =>
    buildServiceEntity(service, language),
  );
  const formEntities = (result.forms ?? []).map((form, index) =>
    buildFormEntity(form, index, language),
  );
  const runtimeEntities = buildRuntimeSignalEntities(result, insights, language);
  const architectureEntities = buildArchitectureEntities(insights, language);

  const entities = [
    ...findingEntities,
    ...apiEntities,
    ...flowEntities,
    ...serviceEntities,
    ...formEntities,
    ...runtimeEntities,
    ...architectureEntities,
  ];

  const entityMap = Object.fromEntries(entities.map((entity) => [entity.id, entity])) as Record<
    string,
    SemanticEntity
  >;

  wireRelations({
    result,
    findingEntities,
    apiEntities,
    flowEntities,
    serviceEntities,
    formEntities,
    entityMap,
    language,
  });

  const narrative = buildNarrative(result, insights, {
    findings: findingEntities,
    apis: apiEntities,
    flows: flowEntities,
    services: serviceEntities,
    forms: formEntities,
  }, language);

  return {
    entities,
    entityMap,
    findings: findingEntities,
    apis: apiEntities,
    flows: flowEntities,
    services: serviceEntities,
    forms: formEntities,
    runtimeSignals: runtimeEntities,
    architectureSignals: architectureEntities,
    narrative,
    opportunities: buildModeOpportunities(mode, {
      findings: findingEntities,
      apis: apiEntities,
      flows: flowEntities,
      services: serviceEntities,
      forms: formEntities,
    }, language),
    modeConfig: buildModeConfig(mode),
    developerFacts: buildDeveloperFacts(result, insights, ui.common.none),
    graphPresets: {
      product: {
        pages: true,
        flows: true,
        apis: false,
        providers: false,
        telemetry: false,
        authBoundaries: false,
        forms: false,
      },
      flow: {
        pages: true,
        flows: true,
        apis: false,
        providers: false,
        telemetry: false,
        authBoundaries: true,
        forms: true,
      },
      qa: {
        pages: true,
        flows: true,
        apis: true,
        providers: false,
        telemetry: false,
        authBoundaries: true,
        forms: true,
      },
      runtime: {
        pages: true,
        flows: true,
        apis: true,
        providers: true,
        telemetry: true,
        authBoundaries: true,
        forms: true,
      },
    },
  };
}

export function buildGraphViewModel(
  workspace: SemanticWorkspace,
  result: DiscoveryResult,
  controls: GraphControlsState,
  selectedEntityId: string | null,
  language: Language,
): GraphViewModel {
  const ui = copy[language];
  const nodes: Node[] = [];
  const edges: Edge[] = [];
  const nodeEntityMap: Record<string, string> = {};
  const visibleEntities = new Set<string>();

  const addNode = (id: string, label: string, x: number, y: number, className: string, entityId?: string) => {
    const isSelected = entityId && entityId === selectedEntityId;
    nodes.push({
      id,
      position: { x, y },
      data: { label },
      className: `${className}${isSelected ? " graph-node-selected" : ""}`,
    });
    if (entityId) nodeEntityMap[id] = entityId;
  };

  const addEdge = (
    id: string,
    source: string,
    target: string,
    label: string,
    highlighted = false,
  ) => {
    edges.push({
      id,
      source,
      target,
      label,
      animated: highlighted,
      style: highlighted ? { stroke: "#29c0a8", strokeWidth: 1.8 } : undefined,
      labelStyle: { fill: "#95a6b8", fontSize: 11 },
    });
  };

  const homeId = "root:home";
  addNode(
    homeId,
    result.target?.title || result.target?.final_url || ui.advanced.graphLabels.home,
    0,
    0,
    "graph-node graph-node-page",
  );

  const flowEntities = workspace.flows.slice(0, 8);
  const serviceEntities = workspace.services;
  const formEntities = workspace.forms;
  const apiEntities = workspace.apis.filter((entity) => {
    const telemetry = String(entity.metadata.apiCategory ?? "").includes("telemetry")
      || String(entity.metadata.apiCategory ?? "").includes("analytics");
    return controls.telemetry ? true : !telemetry;
  });

  if (controls.flows) {
    flowEntities.forEach((flow, index) => {
      const flowNodeId = `node:${flow.id}`;
      addNode(flowNodeId, flow.title, 240, index * 110, "graph-node graph-node-flow", flow.id);
      visibleEntities.add(flow.id);
      addEdge(`edge:${homeId}:${flowNodeId}`, homeId, flowNodeId, ui.advanced.graphLabels.navigatesTo, isRelated(flow.id, selectedEntityId, workspace));
    });
  }

  if (controls.pages) {
    const pageMap = new Map<string, { label: string; y: number; flowId: string }>();
    flowEntities.forEach((flow, flowIndex) => {
      const steps = (flow.metadata.steps as Array<{ label: string; url: string }>) ?? [];
      steps.slice(0, 3).forEach((step, stepIndex) => {
        const key = step.url || `${flow.id}:${step.label}`;
        if (!pageMap.has(key)) {
          pageMap.set(key, {
            label: step.label,
            y: flowIndex * 110 + stepIndex * 32,
            flowId: flow.id,
          });
        }
      });
    });
    [...pageMap.entries()].slice(0, 16).forEach(([key, page], index) => {
      const pageNodeId = `page:${index}`;
      addNode(pageNodeId, page.label, 460, page.y, "graph-node graph-node-page", page.flowId);
      addEdge(
        `edge:${page.flowId}:${pageNodeId}`,
        `node:${page.flowId}`,
        pageNodeId,
        ui.advanced.graphLabels.step,
        isRelated(page.flowId, selectedEntityId, workspace),
      );
    });
  }

  if (controls.forms) {
    formEntities.slice(0, 6).forEach((form, index) => {
      const formNodeId = `node:${form.id}`;
      addNode(formNodeId, form.title, 670, 80 + index * 92, "graph-node graph-node-form", form.id);
      visibleEntities.add(form.id);
      form.relations
        .filter((relation) => relation.type === "belongs_to_flow")
        .slice(0, 1)
        .forEach((relation) => {
          addEdge(
            `edge:${relation.targetId}:${form.id}`,
            `node:${relation.targetId}`,
            formNodeId,
            ui.advanced.graphLabels.containsForm,
            isRelated(form.id, selectedEntityId, workspace),
          );
        });
    });
  }

  if (controls.authBoundaries && workspace.findings.some((item) => item.tags.includes("auth"))) {
    const authNodeId = "auth:boundary";
    addNode(authNodeId, ui.advanced.graphLabels.authBoundary, 670, 0, "graph-node graph-node-auth");
    addEdge(
      `edge:${homeId}:${authNodeId}`,
      homeId,
      authNodeId,
      ui.advanced.graphLabels.authenticatesTo,
      selectedEntityId ? selectedEntityId.includes("auth") : false,
    );
  }

  if (controls.apis) {
    const clusters = new Map<string, SemanticEntity[]>();
    apiEntities.forEach((api) => {
      const domain = String(api.metadata.domain ?? api.title);
      const key = domain || api.id;
      const items = clusters.get(key) ?? [];
      items.push(api);
      clusters.set(key, items);
    });

    [...clusters.entries()].slice(0, 12).forEach(([domain, items], index) => {
      const representative = items[0];
      const nodeId = `api-cluster:${slugify(domain)}`;
      const label = `${String(representative.metadata.method ?? "GET")} ${domain}`;
      addNode(
        nodeId,
        label,
        930,
        index * 78,
        `graph-node ${String(representative.metadata.party) === "first_party" ? "graph-node-api" : "graph-node-external"}`,
        representative.id,
      );
      items.slice(0, 1).forEach((item) => {
        item.relations
          .filter((relation) => relation.type === "used_by_flow")
          .slice(0, 1)
          .forEach((relation) => {
            addEdge(
              `edge:${relation.targetId}:${nodeId}`,
              `node:${relation.targetId}`,
              nodeId,
              ui.advanced.graphLabels.callsApi,
              isRelated(representative.id, selectedEntityId, workspace),
            );
          });
      });
    });
  }

  if (controls.providers) {
    serviceEntities.slice(0, 10).forEach((service, index) => {
      const nodeId = `node:${service.id}`;
      addNode(nodeId, service.title, 1180, index * 88, "graph-node graph-node-service", service.id);
      visibleEntities.add(service.id);
      service.relations
        .filter((relation) => relation.type === "supports_api" || relation.type === "supports_flow")
        .slice(0, 2)
        .forEach((relation) => {
          const source =
            relation.type === "supports_api"
              ? `api-cluster:${slugify(String(workspace.entityMap[relation.targetId]?.metadata.domain ?? relation.targetId))}`
              : `node:${relation.targetId}`;
          addEdge(
            `edge:${source}:${nodeId}`,
            source,
            nodeId,
            ui.advanced.graphLabels.dependsOn,
            isRelated(service.id, selectedEntityId, workspace),
          );
        });
    });
  }

  return { nodes, edges, nodeEntityMap };
}

function buildFindingEntity(finding: RiskFinding, language: Language): SemanticEntity {
  const title = finding.title;
  const category = finding.category ?? "qa";
  const severity = normalizeSeverity(finding.severity);
  return {
    id: `finding:${finding.id}`,
    type: "finding",
    title,
    summary: finding.description ?? fallbackSummaryForFinding(title, language),
    confidence: 1,
    tags: [severity, category, finding.provider ?? "", finding.domain ?? ""].filter(Boolean),
    relations: [],
    metadata: {
      severity,
      category,
      evidence: finding.evidence ?? [],
      recommendation: finding.suggested_next_step ?? "",
      provider: finding.provider ?? null,
      domain: finding.domain ?? null,
      occurrenceCount: finding.occurrence_count ?? 1,
      impact: impactCopyForFinding(category, severity, language),
    },
    qaRelevance: severityToScore(severity),
    riskLevel: severity,
    category,
    sections: [
      { title: language === "es" ? "Por qué importa" : "Why it matters", items: [impactCopyForFinding(category, severity, language)] },
      { title: language === "es" ? "Evidencia" : "Evidence", items: toStringList(finding.evidence, language === "es" ? "Sin evidencia detallada." : "No detailed evidence captured.") },
    ],
    suggestedActions: [finding.suggested_next_step ?? defaultQaActionForFinding(category, language)].filter(Boolean),
  };
}

function buildApiEntity(api: EnrichedApiCandidate, language: Language): SemanticEntity {
  const likelyRole = inferApiRole(api, language);
  const matters = whyApiMatters(api, language);
  return {
    id: `api:${api.method ?? "GET"}:${api.url}`,
    type: "api",
    title: `${api.method ?? "GET"} ${api.url}`,
    summary: likelyRole.summary,
    confidence: api.qa_relevance_score,
    tags: [api.api_category, api.party, api.provider ?? "", api.auth_related ? "auth" : ""].filter(Boolean),
    relations: [],
    metadata: {
      url: api.url,
      method: api.method ?? "GET",
      status: api.status ?? null,
      party: api.party,
      domain: api.domain ?? safeHost(api.url),
      provider: api.provider,
      authRelated: api.auth_related,
      apiCategory: api.api_category,
      likelyRole: likelyRole.title,
      runtimeUsage: matters,
      reason: api.reason ?? "",
    },
    qaRelevance: api.qa_relevance_score,
    riskLevel: api.auth_related ? "medium" : api.party === "first_party" ? "low" : "info",
    category: "api",
    sections: [
      { title: language === "es" ? "Por qué importa" : "Why this API matters", items: matters },
      { title: language === "es" ? "Rol probable" : "Likely role", items: [likelyRole.title] },
    ],
    suggestedActions: buildApiActions(api, language),
  };
}

function buildFlowEntity(flow: NavigationFlow, language: Language): SemanticEntity {
  const authRelevant = flow.type.includes("auth") || flow.steps.some((step) => /login|dashboard|academ/i.test(step.url));
  const suggested = flow.suggested_test_types ?? [];
  return {
    id: `flow:${flow.id}`,
    type: "flow",
    title: flow.name,
    summary:
      language === "es"
        ? `Recorrido de ${flow.steps.length} pasos con foco en ${flow.type.split("_").join(" ")}.`
        : `${flow.steps.length}-step journey centered on ${flow.type.split("_").join(" ")}.`,
    confidence: flow.confidence,
    tags: [flow.type, ...suggested].filter(Boolean),
    relations: [],
    metadata: {
      steps: flow.steps,
      flowType: flow.type,
      suggestedTests: suggested,
      authRelevance: authRelevant ? 0.78 : 0.22,
      smokeRelevance: flow.steps.length > 1 ? 0.82 : 0.55,
      regressionRelevance: suggested.includes("visual_regression") ? 0.76 : 0.62,
      qaValue: flow.qa_value ?? "",
    },
    qaRelevance: flow.confidence,
    riskLevel: authRelevant ? "medium" : "low",
    category: "journey",
    sections: [
      {
        title: language === "es" ? "Journey" : "Journey",
        items: flow.steps.map((step) => `${step.label} -> ${step.url}`),
      },
      {
        title: language === "es" ? "Estrategia sugerida" : "Suggested strategy",
        items: suggested.length ? suggested : [language === "es" ? "Cobertura smoke y regresión visual." : "Smoke coverage and visual regression."],
      },
    ],
    suggestedActions: buildFlowActions(flow, language),
  };
}

function buildServiceEntity(service: ThirdPartySummary, language: Language): SemanticEntity {
  const summary =
    language === "es"
      ? `${service.provider} genera ${service.request_count} requests durante el runtime y ${service.failed_count} fallos observados.`
      : `${service.provider} generates ${service.request_count} runtime requests with ${service.failed_count} observed failures.`;
  return {
    id: `service:${service.provider}`,
    type: "service",
    title: service.provider,
    summary,
    confidence: clamp(service.request_count / 50, 0.28, 0.94),
    tags: [service.main_purpose ?? "", ...(service.resource_types ?? [])].filter(Boolean),
    relations: [],
    metadata: {
      provider: service.provider,
      requestCount: service.request_count,
      failedCount: service.failed_count,
      domains: service.domains ?? [],
      resourceTypes: service.resource_types ?? [],
      purpose: inferServicePurpose(service, language),
      runtimeRelevance: service.request_count > 10 ? "high" : service.request_count > 4 ? "medium" : "low",
      failureImpact: service.failed_count > 0 ? providerFailureImpact(service, language) : language === "es" ? "Impacto visible bajo en la sesión observada." : "Low visible impact in the observed session.",
    },
    qaRelevance: clamp(service.request_count / 40 + service.failed_count / 8, 0.15, 0.92),
    riskLevel: service.failed_count > 0 ? "low" : "info",
    category: "dependency",
    sections: [
      {
        title: language === "es" ? "Rol de dependencia" : "Dependency role",
        items: [inferServicePurpose(service, language)],
      },
      {
        title: language === "es" ? "Perfil de riesgo" : "Risk profile",
        items: [providerFailureImpact(service, language)],
      },
    ],
    suggestedActions: [
      language === "es"
        ? "Separar salud del third-party de la salud funcional first-party."
        : "Separate third-party health from first-party functional health.",
    ],
  };
}

function buildFormEntity(form: DiscoveredForm, index: number, language: Language): SemanticEntity {
  const purpose = inferFormPurpose(form, language);
  const fieldNames = form.input_names ?? [];
  const riskLevel: RiskLevel =
    !form.id && !form.name ? "low" : fieldNames.some((name) => /email|password|phone|mensaje|message/i.test(name)) ? "medium" : "info";
  return {
    id: `form:${index}`,
    type: "form",
    title: form.action || `${language === "es" ? "Formulario" : "Form"} ${index + 1}`,
    summary: purpose,
    confidence: 0.72,
    tags: [form.method ?? "GET", form.visible === false ? "hidden" : "visible"],
    relations: [],
    metadata: {
      action: form.action ?? null,
      method: form.method ?? "GET",
      visible: form.visible ?? true,
      inputNames: fieldNames,
      purpose,
      accessibilityHints: buildAccessibilityHints(form, language),
      validationHints: buildValidationHints(form, language),
      authRelation: /login|auth|account/i.test(form.action ?? "") ? "auth" : "public",
    },
    qaRelevance: fieldNames.length ? 0.78 : 0.52,
    riskLevel,
    category: "form",
    sections: [
      { title: language === "es" ? "Campos" : "Fields", items: fieldNames.length ? fieldNames : [language === "es" ? "Sin nombres de input claros." : "No clear input names detected."] },
      { title: language === "es" ? "Pistas de validación" : "Validation hints", items: buildValidationHints(form, language) },
      { title: language === "es" ? "Pistas de accesibilidad" : "Accessibility hints", items: buildAccessibilityHints(form, language) },
    ],
    suggestedActions: buildFormActions(form, language),
  };
}

function buildRuntimeSignalEntities(
  result: DiscoveryResult,
  insights: DerivedInsights,
  language: Language,
): SemanticEntity[] {
  return [...insights.runtimeFacts.items, ...insights.securityHints.items].map((item, index) => ({
    id: `runtime:${index}:${slugify(item.label)}`,
    type: "runtime_signal",
    title: item.label,
    summary: item.value,
    confidence: 0.7,
    tags: [item.tone ?? "neutral"],
    relations: [],
    metadata: { value: item.value },
    qaRelevance: 0.45,
    riskLevel: item.tone === "warning" ? "medium" : "info",
    category: "runtime",
    sections: [
      {
        title: language === "es" ? "Señal capturada" : "Captured signal",
        items: [item.value],
      },
    ],
    suggestedActions: [],
  }));
}

function buildArchitectureEntities(insights: DerivedInsights, language: Language): SemanticEntity[] {
  return insights.architectureSignals.map((signal) => ({
    id: `architecture:${slugify(signal.label)}`,
    type: "architecture_signal",
    title: signal.label,
    summary: signal.value,
    confidence: inferConfidenceFromDetail(signal.detail),
    tags: ["architecture"],
    relations: [],
    metadata: { detail: signal.detail, value: signal.value },
    qaRelevance: 0.64,
    riskLevel: "info",
    category: "architecture",
    sections: [
      {
        title: language === "es" ? "Lectura arquitectónica" : "Architecture reading",
        items: [signal.detail],
      },
    ],
    suggestedActions: [],
  }));
}

function wireRelations({
  result,
  findingEntities,
  apiEntities,
  flowEntities,
  serviceEntities,
  formEntities,
  entityMap,
  language,
}: {
  result: DiscoveryResult;
  findingEntities: SemanticEntity[];
  apiEntities: SemanticEntity[];
  flowEntities: SemanticEntity[];
  serviceEntities: SemanticEntity[];
  formEntities: SemanticEntity[];
  entityMap: Record<string, SemanticEntity>;
  language: Language;
}) {
  const addBidirectional = (
    fromId: string,
    toId: string,
    fromType: string,
    toType: string,
  ) => {
    if (!entityMap[fromId] || !entityMap[toId]) return;
    if (!entityMap[fromId].relations.some((item) => item.targetId === toId && item.type === fromType)) {
      entityMap[fromId].relations.push({
        targetId: toId,
        type: fromType,
        label: relationLabel(fromType, language),
      });
    }
    if (!entityMap[toId].relations.some((item) => item.targetId === fromId && item.type === toType)) {
      entityMap[toId].relations.push({
        targetId: fromId,
        type: toType,
        label: relationLabel(toType, language),
      });
    }
  };

  flowEntities.forEach((flow) => {
    const steps = (flow.metadata.steps as Array<{ label: string; url: string }>) ?? [];
    apiEntities.forEach((api) => {
      const domain = String(api.metadata.domain ?? "");
      const matching =
        steps.some((step) => step.url.includes(domain))
        || String(api.metadata.reason ?? "").toLowerCase().includes("fetch/xhr")
        || String(api.metadata.url ?? "").includes("/api/");
      if (matching && api.qaRelevance >= 0.28) {
        addBidirectional(flow.id, api.id, "uses_api", "used_by_flow");
      }
    });

    formEntities.forEach((form) => {
      const action = String(form.metadata.action ?? "");
      const matching =
        steps.some((step) => action && step.url.includes(action))
        || /contact|contacto|login|academy|academia/i.test(`${flow.title} ${action} ${form.title}`);
      if (matching) {
        addBidirectional(flow.id, form.id, "contains_form", "belongs_to_flow");
      }
    });

    serviceEntities.forEach((service) => {
      const provider = service.title.toLowerCase();
      const evidence = `${flow.title} ${(flow.metadata.qaValue as string) ?? ""} ${steps.map((step) => step.label).join(" ")}`.toLowerCase();
      const matching =
        evidence.includes("youtube") && provider.includes("youtube")
        || evidence.includes("contact") && provider.includes("maps")
        || evidence.includes("aprende") && provider.includes("youtube");
      if (matching) {
        addBidirectional(flow.id, service.id, "depends_on_service", "supports_flow");
      }
    });
  });

  apiEntities.forEach((api) => {
    const provider = String(api.metadata.provider ?? "");
    serviceEntities.forEach((service) => {
      if (provider && service.title === provider) {
        addBidirectional(api.id, service.id, "served_by_provider", "supports_api");
      }
    });
  });

  findingEntities.forEach((finding) => {
    const blob = `${finding.title} ${finding.summary} ${finding.category ?? ""} ${String(finding.metadata.provider ?? "")} ${String(finding.metadata.domain ?? "")}`.toLowerCase();
    formEntities.forEach((form) => {
      if (blob.includes("form") || blob.includes("formulario")) {
        addBidirectional(finding.id, form.id, "affects_form", "referenced_by_finding");
      }
    });
    apiEntities.forEach((api) => {
      const domain = String(api.metadata.domain ?? "").toLowerCase();
      const provider = String(api.metadata.provider ?? "").toLowerCase();
      if (
        (domain && blob.includes(domain))
        || (provider && blob.includes(provider))
        || (String(finding.metadata.category ?? "").includes("auth") && Boolean(api.metadata.authRelated))
      ) {
        addBidirectional(finding.id, api.id, "impacts_api", "referenced_by_finding");
      }
    });
    serviceEntities.forEach((service) => {
      const provider = service.title.toLowerCase();
      if (provider && blob.includes(provider)) {
        addBidirectional(finding.id, service.id, "impacts_service", "referenced_by_finding");
      }
    });
    flowEntities.forEach((flow) => {
      if (blob.includes("auth") && String(flow.metadata.flowType ?? "").includes("auth")) {
        addBidirectional(finding.id, flow.id, "affects_flow", "referenced_by_finding");
      }
    });
  });

  const authModel = result.inferences?.auth_model?.value ?? "";
  if (authModel.includes("auth")) {
    flowEntities
      .filter((flow) => String(flow.metadata.flowType).includes("auth") || flow.title.toLowerCase().includes("academy"))
      .forEach((flow) => {
        findingEntities
          .filter((finding) => finding.tags.includes("auth"))
          .forEach((finding) => addBidirectional(finding.id, flow.id, "affects_flow", "referenced_by_finding"));
      });
  }
}

function buildNarrative(
  result: DiscoveryResult,
  insights: DerivedInsights,
  groups: {
    findings: SemanticEntity[];
    apis: SemanticEntity[];
    flows: SemanticEntity[];
    services: SemanticEntity[];
    forms: SemanticEntity[];
  },
  language: Language,
): DiscoveryNarrative {
  const appType = result.inferences?.application_type?.value;
  const appTypeConfidence = Number(result.inferences?.application_type?.confidence ?? 0);
  const framework = result.inferences?.frontend_framework?.value;
  const frameworkConfidence = Number(result.inferences?.frontend_framework?.confidence ?? 0);
  const auth = result.inferences?.auth_model?.value;
  const authConfidence = Number(result.inferences?.auth_model?.confidence ?? 0);
  const firstPartyApis = groups.apis.filter((item) => String(item.metadata.party) === "first_party");
  const primaryOpportunities = buildModeOpportunities("qa", groups, language).slice(0, 4).map((item) => item.title);
  const frameworkLabel = framework && frameworkConfidence >= 0.7 && !/^unknown$/i.test(framework)
    ? framework
    : null;
  const appTypeLabel = appType && appTypeConfidence >= 0.8
    ? appType.split("_").join(" ")
    : null;
  const authLabel = auth && authConfidence >= 0.72 && auth.includes("auth");
  const summary =
    language === "es"
      ? `Parece ${appTypeLabel ? `un sitio orientado a ${appTypeLabel}` : "un sitio web analizado"}${frameworkLabel ? ` con frontend ${frameworkLabel}` : ""}${authLabel ? " con una zona autenticada probable" : ""}.`
      : `This appears to be ${appTypeLabel ? `a site oriented to ${appTypeLabel}` : "an analyzed website"}${frameworkLabel ? ` using ${frameworkLabel}` : ""}${authLabel ? " with a likely authenticated area" : ""}.`;

  const bullets =
    language === "es"
      ? [
          `Discovery detectó ${groups.flows.length} flujos navegables y ${groups.forms.length} formularios visibles.`,
          `${firstPartyApis.length} superficies API first-party parecen útiles para QA y arquitectura.`,
          `${groups.services.length} proveedores externos participan en la carga runtime.`,
        ]
      : [
          `Discovery detected ${groups.flows.length} navigable flows and ${groups.forms.length} visible forms.`,
          `${firstPartyApis.length} first-party API surfaces appear useful for QA and architecture review.`,
          `${groups.services.length} external providers contribute to the runtime load.`,
        ];

  return {
    eyebrow: language === "es" ? "Narrativa de discovery" : "Discovery narrative",
    title: language === "es" ? "Lo que este sistema parece ser" : "What this system appears to be",
    summary,
    bullets,
    opportunities: primaryOpportunities,
    metrics: [
      {
        label: language === "es" ? "Flujos" : "Flows",
        value: String(groups.flows.length),
      },
      {
        label: language === "es" ? "Formularios" : "Forms",
        value: String(groups.forms.length),
      },
      {
        label: language === "es" ? "APIs útiles" : "Useful APIs",
        value: String(firstPartyApis.length),
      },
      {
        label: language === "es" ? "Proveedores" : "Providers",
        value: String(groups.services.length),
      },
      {
        label: language === "es" ? "Health" : "Health",
        value: `${Math.round(insights.discoveryHealth.score * 100)}%`,
      },
    ],
  };
}

function buildModeOpportunities(
  mode: AnalysisMode,
  groups: {
    findings: SemanticEntity[];
    apis: SemanticEntity[];
    flows: SemanticEntity[];
    services: SemanticEntity[];
    forms: SemanticEntity[];
  },
  language: Language,
): ModeOpportunity[] {
  const authFlows = groups.flows.filter((flow) => String(flow.metadata.flowType).includes("auth"));
  const firstPartyApis = groups.apis.filter((api) => String(api.metadata.party) === "first_party");
  const telemetryApis = groups.apis.filter((api) => String(api.metadata.apiCategory).includes("telemetry"));

  const base: Record<AnalysisMode, ModeOpportunity[]> = {
    qa: [
      {
        title: language === "es" ? "Cobertura smoke de journeys públicos" : "Public journey smoke coverage",
        summary: language === "es" ? "Los flujos principales ya sugieren rutas de regresión navegable." : "Primary flows already suggest navigable regression paths.",
        score: clamp(groups.flows.length / 7, 0.32, 0.94),
        tags: [language === "es" ? "smoke" : "smoke", language === "es" ? "regresión" : "regression"],
      },
      {
        title: language === "es" ? "Validación de formularios visibles" : "Visible form validation",
        summary: language === "es" ? "Hay formularios suficientes para revisar labels, campos y reglas básicas." : "Visible forms justify reviewing labels, fields, and basic validation rules.",
        score: groups.forms.length ? 0.81 : 0.34,
        tags: [language === "es" ? "formularios" : "forms", language === "es" ? "a11y" : "a11y"],
      },
      {
        title: language === "es" ? "APIs first-party ligadas al producto" : "Product-facing first-party APIs",
        summary: language === "es" ? "Las APIs first-party deberían entrar en smoke funcional y contratos ligeros." : "First-party APIs should feed functional smoke and lightweight contracts.",
        score: clamp(firstPartyApis.length / 4, 0.28, 0.9),
        tags: ["api", language === "es" ? "negocio" : "business"],
      },
    ],
    security: [
      {
        title: language === "es" ? "Superficie de auth y persistencia" : "Auth surface and persistence",
        summary: language === "es" ? "La sesión parece mezclar rutas candidatas autenticadas con storage observable." : "The session suggests authenticated route candidates alongside observable storage persistence.",
        score: authFlows.length ? 0.78 : 0.48,
        tags: ["auth", "storage"],
      },
      {
        title: language === "es" ? "Riesgo por dependencias externas" : "External dependency risk",
        summary: language === "es" ? "Los proveedores de terceros amplían la superficie de exposición y observabilidad." : "Third-party providers expand exposure and observability surfaces.",
        score: clamp(groups.services.length / 10, 0.3, 0.88),
        tags: [language === "es" ? "terceros" : "third-party", "privacy"],
      },
      {
        title: language === "es" ? "Persistencia client-side" : "Client-side persistence",
        summary: language === "es" ? "Storage y cookies deben revisarse como hints, no como pruebas intrusivas." : "Storage and cookies should be reviewed as hints, not intrusive tests.",
        score: groups.findings.some((finding) => finding.tags.includes("auth")) ? 0.72 : 0.46,
        tags: ["cookies", "storage"],
      },
    ],
    architecture: [
      {
        title: language === "es" ? "Topología de runtime y entregas" : "Runtime topology and delivery",
        summary: language === "es" ? "El grafo expone límites entre journeys, APIs y servicios externos." : "The graph exposes boundaries across journeys, APIs, and external services.",
        score: 0.86,
        tags: [language === "es" ? "topología" : "topology", "runtime"],
      },
      {
        title: language === "es" ? "Dependencias agrupadas por proveedor" : "Provider-clustered dependencies",
        summary: language === "es" ? "YouTube, Maps y Analytics dominan parte del runtime observado." : "YouTube, Maps, and Analytics dominate part of the observed runtime.",
        score: clamp(groups.services.length / 8, 0.34, 0.9),
        tags: [language === "es" ? "proveedores" : "providers", "delivery"],
      },
      {
        title: language === "es" ? "Superficie API del sistema" : "System API surface",
        summary: language === "es" ? "La separación entre APIs first-party y ruido third-party mejora la lectura del sistema." : "Separating first-party APIs from third-party noise improves system readability.",
        score: clamp(firstPartyApis.length / 4, 0.28, 0.9),
        tags: ["api", language === "es" ? "arquitectura" : "architecture"],
      },
    ],
    product: [
      {
        title: language === "es" ? "Journeys públicos y hubs de contenido" : "Public journeys and content hubs",
        summary: language === "es" ? "Los flujos detectados permiten leer el producto como un mapa de navegación." : "Detected flows let you read the product as a navigation map.",
        score: clamp(groups.flows.length / 7, 0.34, 0.92),
        tags: [language === "es" ? "journeys" : "journeys", "content"],
      },
      {
        title: language === "es" ? "Superficies de conversión" : "Conversion surfaces",
        summary: language === "es" ? "Formularios, CTAs y zonas academia/contacto marcan puntos de fricción o conversión." : "Forms, CTAs, and academy/contact areas define friction or conversion points.",
        score: groups.forms.length ? 0.77 : 0.4,
        tags: [language === "es" ? "cta" : "cta", language === "es" ? "contacto" : "contact"],
      },
      {
        title: language === "es" ? "Ruido de telemetry a aislar" : "Telemetry noise to isolate",
        summary: language === "es" ? "Separar telemetry permite ver mejor los recorridos del usuario." : "Isolating telemetry makes user journeys easier to understand.",
        score: telemetryApis.length ? 0.72 : 0.38,
        tags: ["telemetry", "journeys"],
      },
    ],
  };

  return base[mode].sort((left, right) => right.score - left.score);
}

function buildModeConfig(mode: AnalysisMode): ModeWorkspaceConfig {
  if (mode === "security") {
    return {
      heroPanels: ["narrative", "health", "opportunities"],
      primaryPanels: ["findings", "services", "semantic", "apis"],
      secondaryPanels: ["forms", "summary"],
      defaultGraphPreset: "qa",
    };
  }
  if (mode === "architecture") {
    return {
      heroPanels: ["narrative", "semantic", "summary"],
      primaryPanels: ["services", "apis", "health", "findings"],
      secondaryPanels: ["flows", "forms"],
      defaultGraphPreset: "runtime",
    };
  }
  if (mode === "product") {
    return {
      heroPanels: ["narrative", "summary", "opportunities"],
      primaryPanels: ["flows", "forms", "findings", "services"],
      secondaryPanels: ["health", "apis"],
      defaultGraphPreset: "product",
    };
  }
  return {
    heroPanels: ["narrative", "opportunities", "health"],
    primaryPanels: ["findings", "flows", "apis", "forms"],
    secondaryPanels: ["services", "semantic", "summary"],
    defaultGraphPreset: "flow",
  };
}

function buildDeveloperFacts(
  result: DiscoveryResult,
  insights: DerivedInsights,
  emptyLabel: string,
) {
  return [
    { label: "Reachable", value: String(Boolean(result.target?.reachable)) },
    { label: "Final URL", value: result.target?.final_url ?? result.target?.url ?? emptyLabel },
    { label: "Framework", value: result.inferences?.frontend_framework?.value ?? emptyLabel },
    { label: "Failed requests", value: String(result.network_capture?.failed_requests?.length ?? 0) },
    { label: "Third-party providers", value: String(insights.highlightedThirdParties.length) },
  ];
}

function buildFormActions(form: DiscoveredForm, language: Language) {
  const actions = [
    language === "es"
      ? "Revisar labels, nombres e identificadores visibles."
      : "Review visible labels, names, and identifiers.",
  ];
  if ((form.input_names ?? []).some((name) => /email|message|telefono|phone/i.test(name))) {
    actions.push(
      language === "es"
        ? "Diseñar casos de validación para campos de contacto."
        : "Design validation cases for contact-oriented fields.",
    );
  }
  return actions;
}

function buildFlowActions(flow: NavigationFlow, language: Language) {
  const tests = flow.suggested_test_types ?? [];
  return [
    language === "es"
      ? `Cubrir este journey con ${tests.join(", ") || "smoke y regresión visual"}.`
      : `Cover this journey with ${tests.join(", ") || "smoke and visual regression"}.`,
  ];
}

function buildApiActions(api: EnrichedApiCandidate, language: Language) {
  const actions = [
    language === "es"
      ? "Conectar este endpoint con journeys y hallazgos antes de priorizar testing."
      : "Connect this endpoint to journeys and findings before prioritizing testing.",
  ];
  if (api.auth_related) {
    actions.push(
      language === "es"
        ? "Solicitar credenciales de test antes de profundizar en auth."
        : "Request test credentials before going deeper into auth.",
    );
  }
  return actions;
}

function inferApiRole(api: EnrichedApiCandidate, language: Language) {
  const category = api.api_category;
  const es = {
    first_party_api: "API funcional de producto",
    auth_api: "API de autenticación",
    telemetry_api: "Telemetría runtime",
    media_api: "Entrega de media o embed",
    analytics_api: "Analytics o tracking",
    third_party_service: "Servicio externo integrado",
    unknown_backend: "Backend probable",
    asset_delivery: "Entrega de assets",
  } as const;
  const en = {
    first_party_api: "Product-facing functional API",
    auth_api: "Authentication API",
    telemetry_api: "Runtime telemetry",
    media_api: "Media delivery or embed",
    analytics_api: "Analytics or tracking",
    third_party_service: "Integrated external service",
    unknown_backend: "Probable backend surface",
    asset_delivery: "Asset delivery",
  } as const;
  const label = language === "es" ? es[category] : en[category];
  return {
    title: label,
    summary:
      language === "es"
        ? `${label} observada durante la exploración runtime.`
        : `${label} observed during runtime exploration.`,
  };
}

function whyApiMatters(api: EnrichedApiCandidate, language: Language) {
  const items = [];
  if (String(api.reason ?? "").toLowerCase().includes("fetch/xhr")) {
    items.push(language === "es" ? "Se observó como request XHR/fetch." : "Observed as an XHR/fetch request.");
  }
  if (api.url.includes("/api/")) {
    items.push(language === "es" ? "La URL tiene forma de endpoint backend." : "The URL looks like a backend endpoint.");
  }
  if (api.party === "first_party") {
    items.push(language === "es" ? "Pertenece a superficie first-party." : "Belongs to the first-party surface.");
  }
  if (api.auth_related) {
    items.push(language === "es" ? "Tiene señales relacionadas con auth o sesión." : "Shows auth or session-related signals.");
  }
  return items.length ? items : [language === "es" ? "Se observó durante la navegación inicial." : "Observed during initial navigation."];
}

function inferServicePurpose(service: ThirdPartySummary, language: Language) {
  const provider = service.provider.toLowerCase();
  if (provider.includes("youtube")) {
    return language === "es"
      ? "Soporta vídeo embebido y experiencia de aprendizaje."
      : "Supports embedded video and learning experience.";
  }
  if (provider.includes("maps")) {
    return language === "es"
      ? "Aporta mapas o localización en journeys públicos."
      : "Provides maps or location support in public journeys.";
  }
  if (provider.includes("analytics")) {
    return language === "es"
      ? "Captura telemetría y actividad de navegación."
      : "Captures telemetry and navigation activity.";
  }
  if (provider.includes("fonts")) {
    return language === "es"
      ? "Entrega tipografía y estética de la interfaz."
      : "Delivers typography and interface styling.";
  }
  return language === "es"
    ? "Participa como dependencia externa del runtime."
    : "Participates as an external runtime dependency.";
}

function providerFailureImpact(service: ThirdPartySummary, language: Language) {
  if (service.failed_count === 0) {
    return language === "es"
      ? "Sin fallos visibles en la captura observada."
      : "No visible failures in the observed capture.";
  }
  if (service.provider.toLowerCase().includes("youtube")) {
    return language === "es"
      ? "Puede degradar contenido multimedia o métricas de reproducción, pero no suele bloquear toda la app."
      : "May degrade multimedia content or playback metrics, but does not usually block the whole app.";
  }
  if (service.provider.toLowerCase().includes("maps")) {
    return language === "es"
      ? "Puede afectar módulos de localización o embeds visibles."
      : "May affect location modules or visible embeds.";
  }
  return language === "es"
    ? "Impacto acotado al proveedor salvo dependencia crítica del journey."
    : "Impact is usually bounded to the provider unless the journey depends on it critically.";
}

function inferFormPurpose(form: DiscoveredForm, language: Language) {
  const action = `${form.action ?? ""} ${form.name ?? ""} ${form.id ?? ""}`.toLowerCase();
  if (/contact|contacto|message|mensaje/.test(action)) {
    return language === "es"
      ? "Parece un formulario de contacto o lead capture."
      : "Appears to be a contact or lead-capture form.";
  }
  if (/login|signin|auth/.test(action)) {
    return language === "es"
      ? "Parece un formulario de acceso o autenticación."
      : "Appears to be a login or authentication form.";
  }
  return language === "es"
    ? "Formulario visible que merece revisión funcional y semántica."
    : "Visible form worth functional and semantic review.";
}

function buildAccessibilityHints(form: DiscoveredForm, language: Language) {
  const hints = [];
  if (!form.id && !form.name) {
    hints.push(
      language === "es"
        ? "No expone id ni name claros; puede dificultar automatización y accesibilidad."
        : "Missing clear id/name; this can hinder automation and accessibility.",
    );
  }
  if (!(form.input_names ?? []).length) {
    hints.push(
      language === "es"
        ? "Los inputs no muestran nombres útiles en la captura actual."
        : "Inputs do not expose useful names in the current capture.",
    );
  }
  return hints.length ? hints : [language === "es" ? "Sin hints de accesibilidad llamativos en esta captura." : "No notable accessibility hints in this capture."];
}

function buildValidationHints(form: DiscoveredForm, language: Language) {
  const fields = form.input_names ?? [];
  const hints = [];
  if (fields.some((name) => /email/i.test(name))) {
    hints.push(language === "es" ? "Validar formato de email y estados vacíos." : "Validate email format and empty-state handling.");
  }
  if (fields.some((name) => /phone|telefono/i.test(name))) {
    hints.push(language === "es" ? "Revisar normalización y longitudes de teléfono." : "Review phone normalization and length handling.");
  }
  if (!fields.length) {
    hints.push(language === "es" ? "Inspeccionar manualmente labels y required states." : "Inspect labels and required states manually.");
  }
  return hints.length ? hints : [language === "es" ? "Construir casos smoke y de validación básica." : "Build smoke and basic validation cases."];
}

function relationLabel(type: string, language: Language) {
  const es: Record<string, string> = {
    uses_api: "Usa API",
    used_by_flow: "Se usa en flujo",
    contains_form: "Contiene formulario",
    belongs_to_flow: "Pertenece al flujo",
    depends_on_service: "Depende del servicio",
    supports_flow: "Soporta flujo",
    served_by_provider: "Servido por proveedor",
    supports_api: "Soporta API",
    affects_form: "Afecta formulario",
    referenced_by_finding: "Referenciado por hallazgo",
    impacts_api: "Impacta API",
    impacts_service: "Impacta servicio",
    affects_flow: "Afecta flujo",
  };
  const en: Record<string, string> = {
    uses_api: "Uses API",
    used_by_flow: "Used by flow",
    contains_form: "Contains form",
    belongs_to_flow: "Belongs to flow",
    depends_on_service: "Depends on service",
    supports_flow: "Supports flow",
    served_by_provider: "Served by provider",
    supports_api: "Supports API",
    affects_form: "Affects form",
    referenced_by_finding: "Referenced by finding",
    impacts_api: "Impacts API",
    impacts_service: "Impacts service",
    affects_flow: "Affects flow",
  };
  return (language === "es" ? es[type] : en[type]) ?? type;
}

function fallbackSummaryForFinding(title: string, language: Language) {
  return language === "es"
    ? `Hallazgo detectado durante el discovery: ${title}.`
    : `Finding detected during discovery: ${title}.`;
}

function defaultQaActionForFinding(category: string, language: Language) {
  if (category === "network") {
    return language === "es"
      ? "Revisar si el fallo afecta journeys first-party o es ruido third-party."
      : "Review whether the failure affects first-party journeys or is third-party noise.";
  }
  return language === "es"
    ? "Usar este hallazgo para orientar el siguiente paso de QA."
    : "Use this finding to shape the next QA step.";
}

function impactCopyForFinding(category: string, severity: RiskLevel, language: Language) {
  if (category === "auth") {
    return language === "es"
      ? "Puede bloquear journeys autenticados y ocultar cobertura funcional crítica."
      : "May block authenticated journeys and hide critical functional coverage.";
  }
  if (category === "network") {
    return severity === "high" || severity === "critical"
      ? language === "es"
        ? "Apunta a una dependencia de red con impacto funcional directo."
        : "Points to a network dependency with direct functional impact."
      : language === "es"
        ? "Conviene separar si el impacto es visible o puro ruido de telemetría."
        : "Worth separating visible impact from pure telemetry noise.";
  }
  if (category === "maintainability") {
    return language === "es"
      ? "Puede degradar automatización, trazabilidad y claridad del sistema."
      : "May degrade automation, traceability, and overall system clarity.";
  }
  return language === "es"
    ? "Es una pista útil para orientar cobertura, riesgos o exploración posterior."
    : "This is a useful hint for coverage, risk, or further exploration.";
}

function normalizeSeverity(value: string): RiskLevel {
  if (value === "critical" || value === "high" || value === "medium" || value === "low") return value;
  return "info";
}

function severityToScore(severity: RiskLevel) {
  return {
    critical: 0.96,
    high: 0.84,
    medium: 0.68,
    low: 0.44,
    info: 0.2,
  }[severity];
}

function toStringList(values: unknown[] | undefined, fallback: string) {
  if (!values?.length) return [fallback];
  return values.slice(0, 6).map((value) => String(value));
}

function inferConfidenceFromDetail(detail: string) {
  const match = detail.match(/(\d+\.\d+)/);
  if (match) return clamp(Number(match[1]), 0.05, 0.99);
  return 0.64;
}

function isRelated(entityId: string, selectedEntityId: string | null, workspace: SemanticWorkspace) {
  if (!selectedEntityId) return false;
  if (selectedEntityId === entityId) return true;
  const selected = workspace.entityMap[selectedEntityId];
  return Boolean(selected?.relations.some((relation) => relation.targetId === entityId));
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function safeHost(input: string) {
  try {
    return new URL(input).host;
  } catch {
    return input;
  }
}

function slugify(input: string) {
  return input.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
}
