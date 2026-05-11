export type DiscoverEngine = "auto" | "playwright";

export interface DiscoverCredentials {
  email: string;
  password: string;
}

export interface DiscoverRequest {
  url: string;
  engine: DiscoverEngine;
  credentials?: DiscoverCredentials;
  run_tests?: boolean;
}

export interface InferenceValue {
  value: string | null;
  confidence: number;
  evidence: string[];
  type: string;
}

export interface RiskFinding {
  id: string;
  severity: string;
  title: string;
  description?: string;
  suggested_next_step?: string;
  occurrence_count?: number;
  evidence?: unknown[];
  provider?: string;
  domain?: string;
  category?: string;
}

export interface ThirdPartySummary {
  provider: string;
  request_count: number;
  failed_count: number;
  domains?: string[];
  resource_types?: string[];
  main_purpose?: string;
}

export interface NavigationFlow {
  id: string;
  name: string;
  type: string;
  confidence: number;
  steps: Array<{ label: string; url: string }>;
  suggested_test_types?: string[];
  evidence?: string[];
  qa_value?: string;
}

export interface ApiCandidate {
  method?: string;
  url: string;
  status?: number | null;
  reason?: string;
  party?: string;
  domain?: string;
}

export interface DiscoveredForm {
  action?: string;
  method?: string;
  input_names?: string[];
  visible?: boolean;
  id?: string;
  name?: string;
}

export interface Clickable {
  text?: string;
  href?: string | null;
  tag?: string;
  aria_label?: string | null;
  visible?: boolean;
}

export interface FormInput {
  name?: string;
  type?: string;
  placeholder?: string;
  value?: string;
}

export interface GeneratedTestFile {
  file_name: string;
  relative_path: string;
  suite_name: string;
  description: string;
  content: string;
  test_names: string[];
}

export interface GeneratedTestSuite {
  framework: string;
  language: string;
  base_url: string;
  artifacts_dir: string;
  suggested_command: string;
  generation_mode: string;
  files: GeneratedTestFile[];
  warnings: string[];
  provider?: string | null;
  model?: string | null;
}

export interface TestFailure {
  test_name: string;
  file_path: string;
  message: string;
  traceback: string;
  screenshot_path?: string | null;
}

export interface TestRunResult {
  executed: boolean;
  success: boolean;
  command: string[];
  return_code?: number | null;
  stdout: string;
  stderr: string;
  duration_seconds: number;
  passed_tests: number;
  failed_tests: number;
  skipped_tests: number;
  total_tests: number;
  failures: TestFailure[];
  artifacts_dir?: string | null;
  junit_xml_path?: string | null;
}

export type DrawerEntityKind = "finding" | "api" | "flow" | "service" | "form";

export interface DrawerEntity {
  kind: DrawerEntityKind;
  title: string;
  payload: Record<string, unknown>;
  relatedApis: ApiCandidate[];
  relatedFlows: NavigationFlow[];
}

export interface DiscoveryResult {
  url?: string;
  target?: {
    url?: string;
    final_url?: string | null;
    title?: string | null;
    reachable?: boolean;
  };
  inferences?: {
    frontend_framework?: InferenceValue;
    application_type?: InferenceValue;
    auth_model?: InferenceValue;
  };
  internal_links?: Array<Record<string, unknown>>;
  external_links?: Array<Record<string, unknown>>;
  clickables?: Clickable[];
  forms?: DiscoveredForm[];
  inputs?: FormInput[];
  cookies?: Array<Record<string, unknown>>;
  storage?: Record<string, unknown>;
  redirects?: Array<Record<string, unknown>>;
  navigation_flows?: NavigationFlow[];
  risk_findings?: RiskFinding[];
  structured_evidence?: {
    api_candidates?: ApiCandidate[];
    storage_keys?: Array<Record<string, unknown>>;
    auth_candidates?: Array<Record<string, unknown>>;
  };
  network_capture?: {
    third_party_summary?: ThirdPartySummary[];
    failed_requests?: Array<Record<string, unknown>>;
    failed_requests_grouped?: Array<Record<string, unknown>>;
    first_party_requests?: Array<Record<string, unknown>>;
    requests?: Array<Record<string, unknown>>;
  };
  runtime_errors?: {
    browser_runtime_error?: {
      message?: string;
      actionable_hint?: string;
    } | null;
  };
  runtime_discovery?: {
    rendering_signals?: string[];
  };
  network_requests?: Array<Record<string, unknown>>;
  generated_tests?: GeneratedTestSuite | null;
  test_run?: TestRunResult | null;
  error?: unknown;
  [key: string]: unknown;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export async function runDiscovery(payload: DiscoverRequest): Promise<DiscoveryResult> {
  const response = await fetch(`${API_BASE_URL}/discover`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    const message = typeof data?.detail?.message === "string" ? data.detail.message : "Discovery request failed.";
    throw new Error(message);
  }
  return data;
}
