# Browser Discovery UI Architecture

## Goal

The Browser Discovery MVP is no longer treated as a JSON viewer.

The frontend now follows this flow:

`capture JSON -> derived insights -> semantic entities -> mode layout -> graph + semantic renderers`

This keeps the backend contract unchanged while turning the UI into a semantic exploration workspace.

## Layers

### 1. Data Capture

Source of truth remains the existing backend payload:

- `BrowserDiscoveryResult.to_dict()`
- FastAPI `/discover`
- existing CLI and renderers

No backend contract was changed.

### 2. Insight Layer

File:

- `web/src/lib/discovery-insights.ts`

Responsibilities:

- API enrichment
- QA relevance scoring
- third-party prioritization
- runtime facts
- health model
- mode spotlight

This layer still works directly from the raw discovery result.

### 3. Entity Normalization Layer

File:

- `web/src/lib/semantic-workspace.ts`

Responsibilities:

- normalize findings, APIs, flows, services, forms, runtime signals and architecture signals into a shared entity model
- attach summaries, confidence, tags, risk level, QA relevance and metadata
- generate semantic relations across entities
- generate discovery narrative
- define mode-specific workspace ordering
- define graph presets and graph controls

Core model:

- `SemanticEntity`
  - `id`
  - `type`
  - `title`
  - `summary`
  - `confidence`
  - `tags`
  - `relations`
  - `metadata`
  - `qaRelevance`
  - `riskLevel`
  - `category`
  - `sections`
  - `suggestedActions`

This is the main semantic contract consumed by the right-side detail panel and graph.

### 4. Semantic Rendering Layer

Main file:

- `web/src/components/EntityDrawer.tsx`

The detail panel is no longer a generic payload renderer.

It now provides entity-specific renderers for:

- finding
- api
- flow
- service
- form
- runtime signal
- architecture signal

Each renderer presents:

- semantic summary
- confidence
- relevance
- why it matters
- evidence or narrative sections
- suggested QA actions
- relationship chips

### 5. Graph System

Files:

- `web/src/components/ArchitectureGraphPanel.tsx`
- `web/src/lib/semantic-workspace.ts`

The graph is now layered instead of being a flat topology dump.

Supported presets:

- `product`
- `flow`
- `runtime`
- `full`

Toggleable graph layers:

- pages
- flows
- APIs
- providers
- telemetry
- auth boundaries
- forms

Graph clustering strategy:

- one node per flow
- grouped page nodes from flow steps
- grouped API nodes by domain
- one node per provider/service

This reduces request-level noise and makes the graph cognitively readable.

### 6. Modes System

Mode drives more than filtering.

Current modes:

- `qa`
- `security`
- `architecture`
- `product`

Mode config is defined in:

- `buildModeConfig()` inside `web/src/lib/semantic-workspace.ts`

Each mode changes:

- hero panel composition
- primary panel ordering
- secondary panel ordering
- default graph preset
- default detail drawer width

### 7. Narrative Layer

Component:

- `web/src/components/NarrativePanel.tsx`

Generator:

- `buildNarrative()` inside `web/src/lib/semantic-workspace.ts`

Purpose:

- explain what the system appears to be
- summarize flows, forms, APIs and providers
- surface primary QA opportunities

This is intended to feel like an analyst’s briefing, not a raw model dump.

### 8. Developer Tools Separation

Component:

- `web/src/components/DeveloperToolsDrawer.tsx`

Raw JSON was moved out of the main overview.

It now lives in a dedicated developer surface so runtime facts and payload inspection do not compete with the primary semantic UX.

## UX Hierarchy

### Tier 1

- Discovery narrative
- Executive summary
- Discovery health
- Mode opportunities

### Tier 2

- findings
- flows
- APIs
- services
- forms

### Tier 3

- semantic grouped facts
- raw developer tools

## Extension Points

Recommended next extensions:

1. Add localized labels for raw enum-like values such as `possible_authenticated_area`
2. Add virtualization for large lists
3. Add graph relation hover-highlighting
4. Add service cluster expansion in graph
5. Add dedicated entity cards for architecture signals and runtime signals
6. Add memoized selectors per panel to reduce rerenders on large payloads

## Compatibility

This refactor preserves:

- existing backend API
- existing JSON contract
- existing discovery pipeline
- CLI compatibility
- current frontend entrypoint

The semantic workspace is a frontend enrichment layer only.
