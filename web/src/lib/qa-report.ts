import { DiscoveryResult, RiskFinding } from "../api";
import { Language } from "../copy";
import { DerivedInsights, EnrichedApiCandidate } from "./discovery-insights";
import { SemanticWorkspace } from "./semantic-workspace";

export interface QaExecutiveSummary {
  targetName: string;
  subtitle: string;
  qaComplexity: string;
  globalRisk: string;
  testingNeed: string;
  criticalAreas: string[];
  suggestedCoverage: string;
  estimatedScenarioCount: number;
  nextMoves: string[];
  topSuite?: {
    title: string;
    priority: "P0" | "P1" | "P2";
    confidence: number;
    scenarios: string[];
    rationale: string;
  };
  decisionRail?: {
    testFirst: string;
    biggestRisk: string;
    fastestWin: string;
    needsCredentials: string;
  };
  coveragePlan?: {
    now: string[];
    next: string[];
    later: string[];
  };
}

export interface QaStrategyCard {
  id: string;
  title: string;
  priority: "P0" | "P1" | "P2";
  confidence: number;
  summary: string;
  reasoning: string[];
  suggestedScenarios: string[];
  associatedRisk: string;
}

export interface QaRiskCard {
  id: string;
  severity: "info" | "low" | "medium" | "high" | "critical";
  title: string;
  summary: string;
  impact: string;
  recommendation: string;
  evidence: string[];
}

export interface QaSuiteCard {
  id: string;
  name: string;
  priority: "P0" | "P1" | "P2";
  scenarioCount: number;
  includes: string[];
  rationale: string;
}

export interface GeneratedSnippet {
  id: string;
  suiteName: string;
  title: string;
  description: string;
  code: string;
}

export interface InferenceExplanation {
  id: string;
  title: string;
  explanation: string;
  bullets: string[];
}

export interface QaReport {
  executive: QaExecutiveSummary;
  strategies: QaStrategyCard[];
  risks: QaRiskCard[];
  suites: QaSuiteCard[];
  snippets: GeneratedSnippet[];
  whyInferred: InferenceExplanation[];
}

export function buildQaReport(
  result: DiscoveryResult,
  insights: DerivedInsights,
  workspace: SemanticWorkspace,
  language: Language,
): QaReport {
  const hasAuthSurface = isAuthSurfaceDetected(result);
  const visibleForms = result.forms?.length ?? 0;
  const flowCount = result.navigation_flows?.length ?? 0;
  const usefulApis = insights.enrichedApis.filter((api) =>
    api.api_category === "first_party_api" || api.api_category === "auth_api" || api.api_category === "unknown_backend",
  );
  const heavyThirdParty = (result.network_capture?.third_party_summary?.length ?? 0) >= 3;
  const scenarioCount = estimateScenarioCount({
    hasAuthSurface,
    visibleForms,
    flowCount,
    usefulApis: usefulApis.length,
    findingCount: insights.prioritizedFindings.length,
  });

  const executive = buildExecutiveSummary(
    result,
    insights,
    scenarioCount,
    hasAuthSurface,
    visibleForms,
    flowCount,
    usefulApis.length,
    language,
  );

  const strategies = buildStrategies(
    result,
    insights.enrichedApis,
    {
      hasAuthSurface,
      visibleForms,
      flowCount,
      usefulApiCount: usefulApis.length,
      heavyThirdParty,
    },
    language,
  );

  const suites = buildSuites(strategies, language);
  const snippets = buildSnippets(result, strategies, language);
  const risks = buildRisks(result, insights.prioritizedFindings, {
    hasAuthSurface,
    heavyThirdParty,
    usefulApiCount: usefulApis.length,
  }, language);
  const whyInferred = buildWhyInferred(result, insights, workspace, language);

  executive.topSuite = buildTopSuite(strategies);
  executive.decisionRail = buildDecisionRail(strategies, risks, hasAuthSurface, language);
  executive.coveragePlan = buildCoveragePlan(strategies, language);

  return {
    executive,
    strategies,
    risks,
    suites,
    snippets,
    whyInferred,
  };
}

function buildTopSuite(strategies: QaStrategyCard[]): QaExecutiveSummary["topSuite"] {
  const top = strategies[0];
  if (!top) return undefined;
  return {
    title: top.title,
    priority: top.priority,
    confidence: top.confidence,
    scenarios: top.suggestedScenarios.slice(0, 4),
    rationale: top.summary,
  };
}

function buildDecisionRail(
  strategies: QaStrategyCard[],
  risks: QaRiskCard[],
  hasAuthSurface: boolean,
  language: Language,
): QaExecutiveSummary["decisionRail"] {
  const top = strategies[0];
  const topRisk = risks[0];
  return {
    testFirst: top?.title ?? text(language, "Pruebas smoke", "Smoke Testing"),
    biggestRisk: topRisk?.title ?? text(language, "Regresión funcional temprana", "Early functional regression"),
    fastestWin: hasAuthSurface
      ? text(language, "Login + ruta protegida", "Login + protected route")
      : text(language, "Homepage + navegación principal", "Homepage + primary navigation"),
    needsCredentials: hasAuthSurface
      ? text(language, "Sí, para cubrir auth y dashboard", "Yes, for auth and dashboard coverage")
      : text(language, "No obligatorias en la primera fase", "Not required in the first phase"),
  };
}

function buildCoveragePlan(
  strategies: QaStrategyCard[],
  language: Language,
): QaExecutiveSummary["coveragePlan"] {
  const ids = strategies.map((item) => item.title);
  return {
    now: ids.slice(0, 2),
    next: ids.slice(2, 4),
    later: ids.slice(4, 6).length
      ? ids.slice(4, 6)
      : [text(language, "Resiliencia de terceros", "Third-party resilience")],
  };
}

function buildExecutiveSummary(
  result: DiscoveryResult,
  insights: DerivedInsights,
  scenarioCount: number,
  hasAuthSurface: boolean,
  visibleForms: number,
  flowCount: number,
  usefulApiCount: number,
  language: Language,
): QaExecutiveSummary {
  const appType = describeApplicationType(result, language);
  const framework = describeFramework(result, language);
  const authLine = describeAuthSurface(result, hasAuthSurface, language);
  const title = result.target?.final_url ?? result.target?.url ?? result.target?.title ?? "Target";

  const complexityScore = (hasAuthSurface ? 2 : 0) + (visibleForms ? 1 : 0) + (flowCount >= 4 ? 2 : 1) + (usefulApiCount >= 3 ? 2 : 0);
  const riskScore = insights.prioritizedFindings.filter((finding) => ["high", "critical"].includes(finding.severity)).length * 2
    + (hasAuthSurface ? 2 : 0)
    + (visibleForms ? 1 : 0);

  return {
    targetName: stripProtocol(title),
    subtitle: buildExecutiveSubtitle(appType, framework, authLine, language),
    qaComplexity: scoreLabel(complexityScore, language),
    globalRisk: riskLabel(riskScore, language),
    testingNeed: buildTestingNeed(result, hasAuthSurface, visibleForms, usefulApiCount, flowCount, language),
    criticalAreas: buildCriticalAreas(result, insights, hasAuthSurface, visibleForms, usefulApiCount, language),
    suggestedCoverage: text(language, "Cobertura automatizable sugerida", "Suggested automatable coverage"),
    estimatedScenarioCount: scenarioCount,
    nextMoves: buildNextMoves(hasAuthSurface, visibleForms, usefulApiCount, flowCount, language),
  };
}

function buildNextMoves(
  hasAuthSurface: boolean,
  visibleForms: number,
  usefulApiCount: number,
  flowCount: number,
  language: Language,
) {
  const items: string[] = [];
  if (hasAuthSurface) {
    items.push(text(language, "Crear una smoke suite de login y rutas protegidas", "Create a smoke suite for login and protected routes"));
  }
  if (flowCount > 0) {
    items.push(text(language, "Automatizar los journeys públicos con mayor valor de regresión", "Automate the public journeys with the highest regression value"));
  }
  if (visibleForms > 0) {
    items.push(text(language, "Validar formularios públicos antes de ampliar cobertura", "Validate public forms before expanding coverage"));
  }
  if (usefulApiCount > 0) {
    items.push(text(language, "Asegurar contratos de APIs críticas detectadas", "Secure the contracts of detected critical APIs"));
  }
  return items.slice(0, 3);
}

function buildCriticalAreas(
  result: DiscoveryResult,
  insights: DerivedInsights,
  hasAuthSurface: boolean,
  visibleForms: number,
  usefulApiCount: number,
  language: Language,
) {
  const items: string[] = [];
  if (hasAuthSurface) {
    items.push(text(language, "Autenticación", "Authentication"));
  }
  if ((result.navigation_flows?.length ?? 0) > 0) {
    items.push(text(language, "Regresión de navegación", "Navigation regression"));
  }
  if (visibleForms > 0) {
    items.push(text(language, "Formularios públicos", "Public forms"));
  }
  if (usefulApiCount > 0) {
    items.push(text(language, "Estabilidad de APIs", "API stability"));
  }
  if ((result.network_capture?.third_party_summary?.length ?? 0) >= 3) {
    items.push(text(language, "Dependencias externas críticas", "Critical external dependencies"));
  }
  return items.slice(0, 4);
}

function buildStrategies(
  result: DiscoveryResult,
  apis: EnrichedApiCandidate[],
  facts: {
    hasAuthSurface: boolean;
    visibleForms: number;
    flowCount: number;
    usefulApiCount: number;
    heavyThirdParty: boolean;
  },
  language: Language,
): QaStrategyCard[] {
  const cards: QaStrategyCard[] = [];

  if (facts.flowCount > 0) {
    cards.push({
      id: "smoke",
      title: text(language, "Pruebas smoke", "Smoke Testing"),
      priority: "P0",
      confidence: clamp(0.78 + facts.flowCount * 0.03, 0.82, 0.96),
      summary: text(
        language,
        "Recomendado porque la aplicación expone recorridos públicos, navegación visible y áreas con alto valor de regresión.",
        "Recommended because the application exposes public journeys, visible navigation, and high-regression-value routes.",
      ),
      reasoning: [
        text(language, `${facts.flowCount} flujos navegables detectados`, `${facts.flowCount} navigable flows detected`),
        text(language, "rutas públicas visibles", "public routes visible"),
        text(language, "CTAs y navegación interna observables", "CTAs and internal navigation observable"),
      ],
      suggestedScenarios: [
        text(language, "homepage carga correctamente", "homepage loads correctly"),
        text(language, "navegación principal funciona", "primary navigation works"),
        text(language, "rutas clave responden", "key routes respond"),
        text(language, "CTAs llevan al destino esperado", "CTAs reach the expected destination"),
      ],
      associatedRisk: text(language, "Regresiones funcionales en rutas críticas públicas.", "Functional regressions on critical public routes."),
    });
  }

  if (facts.hasAuthSurface) {
    cards.push({
      id: "auth",
      title: text(language, "Pruebas de autenticación", "Auth Testing"),
      priority: "P0",
      confidence: 0.91,
      summary: text(
        language,
        "Recomendado porque hay superficies autenticadas probables y recorridos que apuntan a dashboard o academia.",
        "Recommended because likely authenticated surfaces and flows pointing to dashboard or academy were detected.",
      ),
      reasoning: collectAuthReasons(result, language),
      suggestedScenarios: [
        text(language, "validación de login", "login validation"),
        text(language, "credenciales inválidas", "invalid credentials"),
        text(language, "persistencia de sesión", "session persistence"),
        text(language, "logout y expiración", "logout and expiry"),
      ],
      associatedRisk: text(language, "Usuarios bloqueados o rutas protegidas expuestas tras regresiones de auth.", "Users blocked or protected routes exposed after auth regressions."),
    });
  }

  if (facts.visibleForms > 0) {
    cards.push({
      id: "forms",
      title: text(language, "Validación de formularios", "Form Validation"),
      priority: "P1",
      confidence: clamp(0.68 + facts.visibleForms * 0.05, 0.72, 0.9),
      summary: text(
        language,
        "Recomendado porque hay formularios visibles con campos interactivos que requieren validación funcional y UX.",
        "Recommended because visible forms with interactive fields require functional and UX validation.",
      ),
      reasoning: [
        text(language, `${facts.visibleForms} formularios visibles detectados`, `${facts.visibleForms} visible forms detected`),
        text(language, `${result.inputs?.length ?? 0} inputs observados`, `${result.inputs?.length ?? 0} inputs observed`),
      ],
      suggestedScenarios: [
        text(language, "campos obligatorios", "required fields"),
        text(language, "email inválido", "invalid email"),
        text(language, "submit correcto", "successful submit"),
        text(language, "mensajes de error claros", "clear error messaging"),
      ],
      associatedRisk: text(language, "Pérdida de leads o fricción de conversión en formularios públicos.", "Lead loss or conversion friction on public forms."),
    });
  }

  if (facts.usefulApiCount > 0) {
    cards.push({
      id: "api-contract",
      title: text(language, "Testing de contrato API", "API Contract Testing"),
      priority: facts.hasAuthSurface ? "P0" : "P1",
      confidence: clamp(0.62 + facts.usefulApiCount * 0.06, 0.74, 0.93),
      summary: text(
        language,
        "Recomendado porque se detectaron superficies backend plausibles que condicionan contenido, navegación o autenticación.",
        "Recommended because plausible backend surfaces were detected that condition content, navigation, or authentication.",
      ),
      reasoning: collectApiReasons(apis, language),
      suggestedScenarios: [
        text(language, "status y esquema esperados", "expected status and schema"),
        text(language, "contratos estables de respuesta", "stable response contracts"),
        text(language, "errores controlados", "controlled error handling"),
        text(language, "degradación de frontend ante fallos", "frontend degradation on failure"),
      ],
      associatedRisk: text(language, "Roturas backend silenciosas que invalidan journeys o contenido.", "Silent backend breakages invalidating journeys or content."),
    });
  }

  cards.push({
    id: "navigation",
    title: text(language, "Regresión de navegación", "Navigation Regression"),
    priority: facts.flowCount >= 4 ? "P0" : "P1",
    confidence: clamp(0.7 + facts.flowCount * 0.03, 0.76, 0.92),
    summary: text(
      language,
      "Recomendado porque la app depende de múltiples rutas, hubs de contenido y enlaces internos que deben mantenerse estables.",
      "Recommended because the app depends on multiple routes, content hubs, and internal links that must remain stable.",
    ),
    reasoning: [
      text(language, `${result.internal_links?.length ?? 0} enlaces internos detectados`, `${result.internal_links?.length ?? 0} internal links detected`),
      text(language, `${facts.flowCount} journeys inferidos`, `${facts.flowCount} inferred journeys`),
    ],
    suggestedScenarios: [
      text(language, "transiciones entre rutas", "route transitions"),
      text(language, "links de cabecera y footer", "header and footer links"),
      text(language, "CTAs internas", "internal CTAs"),
      text(language, "rutas de contenido", "content routes"),
    ],
    associatedRisk: text(language, "Navegación inconsistente y regresiones visibles de UX.", "Inconsistent navigation and visible UX regressions."),
  });

  if (facts.heavyThirdParty) {
    cards.push({
      id: "resilience",
      title: text(language, "Resiliencia de terceros", "Third-party Resilience"),
      priority: "P2",
      confidence: 0.73,
      summary: text(
        language,
        "Recomendado porque la experiencia depende de varios proveedores externos que pueden degradar el render o el contenido.",
        "Recommended because the experience depends on several external providers that may degrade rendering or content.",
      ),
      reasoning: [
        text(language, `${result.network_capture?.third_party_summary?.length ?? 0} proveedores externos detectados`, `${result.network_capture?.third_party_summary?.length ?? 0} external providers detected`),
        text(language, "embeds y servicios externos visibles en runtime", "embeds and external services visible at runtime"),
      ],
      suggestedScenarios: [
        text(language, "degradación elegante sin terceros", "graceful degradation without third parties"),
        text(language, "fallback visual", "visual fallback"),
        text(language, "placeholders de contenido", "content placeholders"),
      ],
      associatedRisk: text(language, "UX afectada por dependencias externas aunque el core del producto siga vivo.", "UX affected by external dependencies even if the product core remains alive."),
    });
  }

  return cards.sort((left, right) => priorityRank(left.priority) - priorityRank(right.priority) || right.confidence - left.confidence);
}

function buildSuites(strategies: QaStrategyCard[], language: Language): QaSuiteCard[] {
  return strategies.slice(0, 4).map((strategy) => ({
    id: strategy.id,
    name: strategy.title,
    priority: strategy.priority,
    scenarioCount: Math.max(4, Math.round(strategy.suggestedScenarios.length * 2.8)),
    includes: strategy.suggestedScenarios.slice(0, 4),
    rationale: text(
      language,
      `Suite prioritaria porque ${strategy.reasoning[0]?.toLowerCase() ?? "hay señales suficientes de riesgo QA"}.`,
      `Priority suite because ${strategy.reasoning[0]?.toLowerCase() ?? "there is enough QA risk signal"}.`,
    ),
  }));
}

function buildSnippets(
  result: DiscoveryResult,
  strategies: QaStrategyCard[],
  language: Language,
): GeneratedSnippet[] {
  const snippets: GeneratedSnippet[] = [];
  const firstForm = result.forms?.[0];
  const contactPath = detectRoute(result, ["contact", "contacto"]);
  const authPath = detectRoute(result, ["dashboard", "academia", "academy", "login"]);
  const publicRoute = detectRoute(result, ["aprende", "blog", "learn"]) ?? result.target?.final_url ?? result.target?.url ?? "/";

  if (strategies.some((item) => item.id === "auth")) {
    snippets.push({
      id: "snippet-auth-guard",
      suiteName: text(language, "Suite de autenticación", "Auth Suite"),
      title: text(language, "dashboard requiere autenticación", "dashboard requires authentication"),
      description: text(language, "Comprueba que una ruta protegida no sea accesible sin sesión.", "Checks that a protected route is not accessible without a session."),
      code: `test('${text(language, "dashboard requiere autenticación", "dashboard requires authentication")}', async ({ page }) => {\n  await page.goto('${authPath ?? "/dashboard"}');\n\n  await expect(page).toHaveURL(/login|signin|academia|academy/);\n});`,
    });
  }

  snippets.push({
    id: "snippet-navigation-smoke",
    suiteName: text(language, "Suite smoke", "Smoke Suite"),
    title: text(language, "la navegación pública principal funciona", "primary public navigation works"),
    description: text(language, "Valida que una ruta pública clave responde y renderiza contenido esperado.", "Validates that a key public route responds and renders expected content."),
    code: `test('${text(language, "la navegación pública principal funciona", "primary public navigation works")}', async ({ page }) => {\n  await page.goto('${publicRoute}');\n\n  await expect(page.locator('body')).toContainText(/${escapeRegexSnippet(result.target?.title ?? "TheQAHub")}/i);\n});`,
  });

  if (firstForm || contactPath) {
    const action = firstForm?.action || contactPath || "/contact";
    snippets.push({
      id: "snippet-form-validation",
      suiteName: text(language, "Suite de validación de formularios", "Form Validation Suite"),
      title: text(language, "el formulario valida email inválido", "form validates invalid email"),
      description: text(language, "Ejemplo base para validar errores funcionales sin depender del backend final.", "Baseline example to validate functional errors without depending on the final backend."),
      code: `test('${text(language, "el formulario valida email inválido", "form validates invalid email")}', async ({ page }) => {\n  await page.goto('${action}');\n\n  await page.fill('input[type=\"email\"], [name=\"email\"]', 'invalid');\n  await page.click('button[type=\"submit\"], input[type=\"submit\"]');\n\n  await expect(page.locator('text=/email|correo|invalid/i')).toBeVisible();\n});`,
    });
  }

  if (strategies.some((item) => item.id === "api-contract")) {
    snippets.push({
      id: "snippet-api-contract",
      suiteName: text(language, "Suite de contrato API", "API Contract Suite"),
      title: text(language, "la API crítica responde con contrato válido", "critical API responds with valid contract"),
      description: text(language, "Plantilla inicial para endpoints first-party o backend-like detectados.", "Starter template for detected first-party or backend-like endpoints."),
      code: `test('${text(language, "la API crítica responde con contrato válido", "critical API responds with valid contract")}', async ({ request }) => {\n  const response = await request.get('${detectUsefulApi(result) ?? "/api/health"}');\n\n  expect(response.ok()).toBeTruthy();\n  const payload = await response.json();\n  expect(payload).toBeDefined();\n});`,
    });
  }

  return snippets;
}

function buildRisks(
  result: DiscoveryResult,
  findings: RiskFinding[],
  facts: {
    hasAuthSurface: boolean;
    heavyThirdParty: boolean;
    usefulApiCount: number;
  },
  language: Language,
): QaRiskCard[] {
  const risks: QaRiskCard[] = [];

  if (facts.hasAuthSurface) {
    risks.push({
      id: "risk-auth-surface",
      severity: "high",
      title: text(language, "Superficie autenticada sin cobertura visible E2E", "Authenticated surface without visible E2E coverage"),
      summary: text(language, "Se detectaron rutas o journeys que apuntan a dashboard, academia o auth.", "Routes or journeys pointing to dashboard, academy, or auth were detected."),
      impact: text(language, "Un fallo de auth puede bloquear acceso a usuarios reales o exponer rutas protegidas.", "An auth failure may block real users or expose protected routes."),
      recommendation: text(language, "Crear suite P0 de login, rutas protegidas y persistencia de sesión.", "Create a P0 suite for login, protected routes, and session persistence."),
      evidence: collectAuthReasons(result, language),
    });
  }

  if (facts.heavyThirdParty) {
    risks.push({
      id: "risk-third-party-ux",
      severity: "medium",
      title: text(language, "Dependencia UX fuerte de terceros", "Heavy third-party UX dependency"),
      summary: text(language, "La experiencia visible depende de embeds o proveedores externos.", "Visible experience depends on embeds or external providers."),
      impact: text(language, "Cortes parciales de terceros pueden degradar contenido, mapas, media o tracking funcional.", "Partial third-party outages may degrade content, maps, media, or functional tracking."),
      recommendation: text(language, "Añadir tests de degradación elegante e interceptación selectiva de red.", "Add graceful degradation and selective network interception tests."),
      evidence: (result.network_capture?.third_party_summary ?? []).slice(0, 3).map((service) => service.provider),
    });
  }

  if (facts.usefulApiCount > 0) {
    risks.push({
      id: "risk-api-surface",
      severity: "medium",
      title: text(language, "Superficie API con impacto funcional", "Functional-impact API surface"),
      summary: text(language, "Se detectaron endpoints que probablemente soportan contenido, navegación o autenticación.", "Endpoints likely supporting content, navigation, or authentication were detected."),
      impact: text(language, "Roturas backend pueden romper journeys sin ser visibles hasta tarde.", "Backend breakages may break journeys without being obvious until late."),
      recommendation: text(language, "Priorizar contratos y checks smoke para APIs first-party o backend-like.", "Prioritize contract and smoke checks for first-party or backend-like APIs."),
      evidence: findings
        .filter((finding) => finding.category === "network" || finding.category === "auth")
        .slice(0, 3)
        .map((finding) => finding.title),
    });
  }

  findings
    .filter((finding) => ["high", "critical", "medium"].includes(finding.severity))
    .slice(0, 3)
    .forEach((finding) => {
      risks.push({
        id: `finding:${finding.id}`,
        severity: normalizeSeverity(finding.severity),
        title: finding.title,
        summary: finding.description ?? text(language, "Riesgo funcional detectado durante el discovery.", "Functional risk detected during discovery."),
        impact: finding.description ?? text(language, "Puede afectar recorridos críticos o la estabilidad del sistema.", "May affect critical journeys or system stability."),
        recommendation: finding.suggested_next_step ?? text(language, "Convertir este riesgo en cobertura automatizada o smoke prioritaria.", "Turn this risk into automated or priority smoke coverage."),
        evidence: (finding.evidence ?? []).slice(0, 3).map((item) => String(item)),
      });
    });

  return dedupeRisks(risks).slice(0, 5);
}

function buildWhyInferred(
  result: DiscoveryResult,
  insights: DerivedInsights,
  workspace: SemanticWorkspace,
  language: Language,
): InferenceExplanation[] {
  const items: InferenceExplanation[] = [];

  items.push({
    id: "why-auth",
    title: text(language, "Por qué recomendamos auth testing", "Why we recommended auth testing"),
    explanation: text(language, "La recomendación nace de señales de ruta, journeys y surfaces que sugieren sesión o acceso protegido.", "The recommendation comes from route, journey, and surface signals suggesting session or protected access."),
    bullets: collectAuthReasons(result, language),
  });

  items.push({
    id: "why-navigation",
    title: text(language, "Por qué recomendamos navegación y smoke", "Why we recommended navigation and smoke"),
    explanation: text(language, "Vimos suficientes journeys y rutas públicas como para justificar cobertura de regresión temprana.", "We saw enough journeys and public routes to justify early regression coverage."),
    bullets: [
      text(language, `${result.navigation_flows?.length ?? 0} flujos de navegación inferidos`, `${result.navigation_flows?.length ?? 0} navigation flows inferred`),
      text(language, `${result.internal_links?.length ?? 0} enlaces internos visibles`, `${result.internal_links?.length ?? 0} visible internal links`),
      ...workspace.flows.slice(0, 2).map((flow) => flow.title),
    ],
  });

  if ((result.forms?.length ?? 0) > 0) {
    items.push({
      id: "why-forms",
      title: text(language, "Por qué recomendamos validación de formularios", "Why we recommended form validation"),
      explanation: text(language, "Los formularios públicos observados son superficies de riesgo funcional y de conversión.", "Observed public forms are functional and conversion-risk surfaces."),
      bullets: [
        text(language, `${result.forms?.length ?? 0} formularios visibles`, `${result.forms?.length ?? 0} visible forms`),
        text(language, `${result.inputs?.length ?? 0} campos interactivos`, `${result.inputs?.length ?? 0} interactive fields`),
        ...workspace.forms.slice(0, 2).map((form) => form.title),
      ],
    });
  }

  if (insights.enrichedApis.some((api) => api.api_category === "first_party_api" || api.api_category === "auth_api" || api.api_category === "unknown_backend")) {
    items.push({
      id: "why-api",
      title: text(language, "Por qué recomendamos API contract testing", "Why we recommended API contract testing"),
      explanation: text(language, "Las señales backend detectadas apuntan a contratos que pueden romper navegación, contenido o auth.", "Detected backend signals point to contracts that may break navigation, content, or auth."),
      bullets: collectApiReasons(insights.enrichedApis, language),
    });
  }

  return items;
}

function estimateScenarioCount(input: {
  hasAuthSurface: boolean;
  visibleForms: number;
  flowCount: number;
  usefulApis: number;
  findingCount: number;
}) {
  return Math.max(
    12,
    input.flowCount * 4 + input.visibleForms * 3 + input.usefulApis * 2 + (input.hasAuthSurface ? 8 : 0) + Math.min(input.findingCount, 8),
  );
}

function buildSuitesPriorityText(priority: "P0" | "P1" | "P2", language: Language) {
  if (priority === "P0") return text(language, "Crítica", "Critical");
  if (priority === "P1") return text(language, "Alta", "High");
  return text(language, "Media", "Medium");
}

export function formatStrategyConfidence(confidence: number, language: Language) {
  if (confidence >= 0.9) return text(language, "Muy alta", "Very high");
  if (confidence >= 0.78) return text(language, "Alta", "High");
  if (confidence >= 0.62) return text(language, "Media", "Medium");
  return text(language, "Baja", "Low");
}

export function formatSuitePriority(priority: "P0" | "P1" | "P2", language: Language) {
  return buildSuitesPriorityText(priority, language);
}

function scoreLabel(score: number, language: Language) {
  if (score >= 6) return text(language, "Media-alta", "Medium-high");
  if (score >= 4) return text(language, "Media", "Medium");
  return text(language, "Baja-media", "Low-medium");
}

function riskLabel(score: number, language: Language) {
  if (score >= 6) return text(language, "Alta", "High");
  if (score >= 3) return text(language, "Media", "Medium");
  return text(language, "Baja", "Low");
}

function collectAuthReasons(result: DiscoveryResult, language: Language) {
  const bullets: string[] = [];
  const authValue = result.inferences?.auth_model?.value;
  if (authValue) bullets.push(text(language, `modelo auth inferido: ${humanize(authValue)}`, `inferred auth model: ${humanize(authValue)}`));
  const authLinks = (result.internal_links ?? [])
    .map((item) => String(item.url ?? item.href ?? item.text ?? ""))
    .filter((value) => /dashboard|login|academy|academia|account|perfil/i.test(value))
    .slice(0, 2);
  bullets.push(...authLinks);
  const flowNames = (result.navigation_flows ?? [])
    .map((flow) => flow.name)
    .filter((name) => /auth|academy|dashboard|login/i.test(name))
    .slice(0, 2);
  bullets.push(...flowNames);
  return bullets.filter(Boolean).slice(0, 4);
}

function collectApiReasons(apis: EnrichedApiCandidate[], language: Language) {
  return apis
    .filter((api) => api.api_category === "first_party_api" || api.api_category === "auth_api" || api.api_category === "unknown_backend")
    .slice(0, 4)
    .map((api) =>
      text(
        language,
        `${api.method ?? "GET"} ${stripProtocol(api.url)} · ${humanize(api.api_category)}`,
        `${api.method ?? "GET"} ${stripProtocol(api.url)} · ${humanize(api.api_category)}`,
      ),
    );
}

function dedupeRisks(risks: QaRiskCard[]) {
  const seen = new Set<string>();
  return risks.filter((risk) => {
    const key = `${risk.title}:${risk.severity}`;
    if (seen.has(key)) return false;
    seen.add(key);
    return true;
  });
}

function priorityRank(priority: "P0" | "P1" | "P2") {
  return { P0: 0, P1: 1, P2: 2 }[priority];
}

function detectRoute(result: DiscoveryResult, tokens: string[]) {
  const values = [
    ...(result.internal_links ?? []).map((item) => String(item.url ?? item.href ?? "")),
    ...(result.navigation_flows ?? []).flatMap((flow) => flow.steps.map((step) => step.url)),
  ];
  return values.find((value) => tokens.some((token) => value.toLowerCase().includes(token)));
}

function detectUsefulApi(result: DiscoveryResult) {
  return (result.structured_evidence?.api_candidates ?? []).find((api) => /\/api\/|dashboard|auth|login/i.test(api.url))?.url;
}

function normalizeSeverity(severity: string): QaRiskCard["severity"] {
  if (severity === "critical" || severity === "high" || severity === "medium" || severity === "low") return severity;
  return "info";
}

function isAuthSurfaceDetected(result: DiscoveryResult) {
  const authModel = result.inferences?.auth_model?.value ?? "";
  const authConfidence = Number(result.inferences?.auth_model?.confidence ?? 0);
  if (authConfidence >= 0.72 && /auth|dashboard|academy|academia|protected|session/i.test(authModel)) return true;
  return [
    ...(result.internal_links ?? []).map((item) => String(item.url ?? item.href ?? item.text ?? "")),
    ...(result.navigation_flows ?? []).map((flow) => flow.name),
  ].some((value) => /dashboard|login|signin|academy|academia|protected|private/i.test(value));
}

function text(language: Language, es: string, en: string) {
  return language === "es" ? es : en;
}

function humanize(value: string | null | undefined) {
  if (!value) return null;
  return value.replace(/_/g, " ");
}

function describeApplicationType(result: DiscoveryResult, language: Language) {
  const value = result.inferences?.application_type?.value;
  const confidence = Number(result.inferences?.application_type?.confidence ?? 0);
  if (!value || confidence < 0.8) {
    return text(language, "sitio web analizado", "analyzed website");
  }

  const mapping: Record<string, { es: string; en: string }> = {
    educational_content_platform: {
      es: "plataforma de contenido educativo",
      en: "educational content platform",
    },
    search_engine: {
      es: "motor de búsqueda",
      en: "search engine",
    },
    personalized_video_platform: {
      es: "plataforma de vídeo personalizada",
      en: "personalized video platform",
    },
    saas_dashboard: {
      es: "dashboard SaaS",
      en: "SaaS dashboard",
    },
    marketing_site: {
      es: "sitio marketing",
      en: "marketing site",
    },
    marketing_or_corporate_site: {
      es: "sitio corporativo o de marketing",
      en: "corporate or marketing site",
    },
    ecommerce_site: {
      es: "sitio e-commerce",
      en: "e-commerce site",
    },
    documentation_portal: {
      es: "portal de documentación",
      en: "documentation portal",
    },
    content_platform: {
      es: "plataforma de contenidos",
      en: "content platform",
    },
    news_or_media_site: {
      es: "sitio de noticias o media",
      en: "news or media site",
    },
    web_application_with_account_surfaces: {
      es: "aplicación web con áreas de cuenta",
      en: "web application with account areas",
    },
    general_web_application: {
      es: "sitio o aplicación web general",
      en: "general web application",
    },
  };

  const mapped = mapping[value];
  if (mapped) return language === "es" ? mapped.es : mapped.en;
  return language === "es" ? "sitio web analizado" : "analyzed website";
}

function describeFramework(result: DiscoveryResult, language: Language) {
  const value = result.inferences?.frontend_framework?.value;
  const confidence = Number(result.inferences?.frontend_framework?.confidence ?? 0);
  if (!value || confidence < 0.7 || /^unknown$/i.test(value)) {
    return null;
  }

  const mapping: Record<string, { es: string; en: string }> = {
    react: { es: "React", en: "React" },
    vue: { es: "Vue", en: "Vue" },
    angular: { es: "Angular", en: "Angular" },
    svelte: { es: "Svelte", en: "Svelte" },
    nextjs: { es: "Next.js", en: "Next.js" },
    "next.js": { es: "Next.js", en: "Next.js" },
    nuxt: { es: "Nuxt", en: "Nuxt" },
    astro: { es: "Astro", en: "Astro" },
    vite: { es: "Vite", en: "Vite" },
  };

  const normalized = value.toLowerCase();
  const mapped = mapping[normalized];
  return mapped ? (language === "es" ? mapped.es : mapped.en) : value;
}

function describeAuthSurface(result: DiscoveryResult, hasAuthSurface: boolean, language: Language) {
  if (!hasAuthSurface) return null;
  const confidence = Number(result.inferences?.auth_model?.confidence ?? 0);
  if (confidence < 0.72) {
    return text(language, "con acceso de cuenta o sesión observado", "with observed account or sign-in access");
  }
  return text(language, "con áreas autenticadas probables", "with likely authenticated areas");
}

function buildExecutiveSubtitle(
  appType: string,
  framework: string | null,
  authLine: string | null,
  language: Language,
) {
  const parts: string[] = [appType];
  if (framework) {
    parts.push(language === "es" ? `con frontend ${framework}` : `using ${framework}`);
  }
  if (authLine) {
    parts.push(authLine);
  }
  return `${parts.join(" ")}.`;
}

function buildTestingNeed(
  result: DiscoveryResult,
  hasAuthSurface: boolean,
  visibleForms: number,
  usefulApiCount: number,
  flowCount: number,
  language: Language,
) {
  const areas: string[] = [];
  if (flowCount > 0) areas.push(text(language, "smoke", "smoke"));
  if (hasAuthSurface) areas.push(text(language, "auth", "auth"));
  if ((result.internal_links?.length ?? 0) > 5 || flowCount > 1) {
    areas.push(text(language, "navegación", "navigation"));
  }
  if (visibleForms > 0) areas.push(text(language, "validación funcional", "functional validation"));
  if (usefulApiCount > 0) areas.push(text(language, "contrato API", "API contract"));

  const uniqueAreas = Array.from(new Set(areas));
  if (uniqueAreas.length === 0) {
    return text(
      language,
      "La aplicación necesita una primera cobertura smoke para validar carga, navegación básica y estabilidad visible.",
      "The application needs an initial smoke layer to validate load, basic navigation, and visible stability.",
    );
  }

  const listed = joinHumanList(uniqueAreas, language);
  return text(
    language,
    `La aplicación necesita cobertura prioritaria de ${listed}.`,
    `The application needs priority coverage for ${listed}.`,
  );
}

function joinHumanList(values: string[], language: Language) {
  if (values.length === 1) return values[0];
  if (values.length === 2) {
    return language === "es" ? `${values[0]} y ${values[1]}` : `${values[0]} and ${values[1]}`;
  }
  const head = values.slice(0, -1).join(", ");
  const tail = values[values.length - 1];
  return language === "es" ? `${head} y ${tail}` : `${head}, and ${tail}`;
}

function stripProtocol(value: string) {
  return value.replace(/^https?:\/\//, "");
}

function clamp(value: number, min: number, max: number) {
  return Math.max(min, Math.min(max, value));
}

function escapeRegexSnippet(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
