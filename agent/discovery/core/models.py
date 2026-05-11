"""
Core models for Browser Discovery Engine.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from agent.testing.models import GeneratedTestSuite, TestRunResult


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class DiscoveryOptions:
    depth: int = 1
    timeout_ms: int = 15000
    capture_screenshots: bool = False
    screenshots_dir: str = "artifacts/browser_discovery"
    max_pages: int = 10
    user_agent: str = "TheQAHub-Agent/1.0 (browser-discovery)"
    wait_after_load_ms: int = 1200


@dataclass
class BrowserDiscoveryResult:
    url: str
    engine_used: str
    final_url: Optional[str] = None
    title: Optional[str] = None
    schema_version: str = "browser_discovery.v1"
    phase: str = "browser_discovery"
    generated_at: str = field(default_factory=utc_now_iso)
    rendering_signals: list[str] = field(default_factory=list)
    internal_links: list[dict[str, Any]] = field(default_factory=list)
    external_links: list[dict[str, Any]] = field(default_factory=list)
    clickables: list[dict[str, Any]] = field(default_factory=list)
    forms: list[dict[str, Any]] = field(default_factory=list)
    inputs: list[dict[str, Any]] = field(default_factory=list)
    console_errors: list[dict[str, Any]] = field(default_factory=list)
    page_errors: list[dict[str, Any]] = field(default_factory=list)
    network_requests: list[dict[str, Any]] = field(default_factory=list)
    xhr_fetch_requests: list[dict[str, Any]] = field(default_factory=list)
    cookies: list[dict[str, Any]] = field(default_factory=list)
    storage: dict[str, list[dict[str, Any]]] = field(
        default_factory=lambda: {"localStorage": [], "sessionStorage": []}
    )
    redirects: list[dict[str, Any]] = field(default_factory=list)
    timings: dict[str, Any] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    reachable: bool = False
    error: Optional[Any] = None
    raw_evidence: list[str] = field(default_factory=list)
    target: dict[str, Any] = field(default_factory=dict)
    runtime_discovery: dict[str, Any] = field(default_factory=dict)
    network_capture: dict[str, Any] = field(default_factory=dict)
    runtime_errors: dict[str, Any] = field(default_factory=dict)
    structured_evidence: dict[str, Any] = field(default_factory=dict)
    inferences: dict[str, Any] = field(default_factory=dict)
    risk_findings: list[dict[str, Any]] = field(default_factory=list)
    navigation_flows: list[dict[str, Any]] = field(default_factory=list)
    recommendations: dict[str, Any] = field(default_factory=dict)
    authenticated_discovery: dict[str, Any] = field(default_factory=dict)
    generated_tests: GeneratedTestSuite | None = None
    test_run: TestRunResult | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "phase": self.phase,
            "generated_at": self.generated_at,
            "engine_used": self.engine_used,
            "target": self.target,
            "runtime_discovery": self.runtime_discovery,
            "network_capture": self.network_capture,
            "runtime_errors": self.runtime_errors,
            "structured_evidence": self.structured_evidence,
            "inferences": self.inferences,
            "risk_findings": self.risk_findings,
            "navigation_flows": self.navigation_flows,
            "recommendations": self.recommendations,
            "authenticated_discovery": self.authenticated_discovery,
            "generated_tests": self.generated_tests.to_dict() if self.generated_tests else None,
            "test_run": self.test_run.to_dict() if self.test_run else None,
            "url": self.url,
            "final_url": self.final_url,
            "title": self.title,
            "rendering_signals": self.rendering_signals,
            "internal_links": self.internal_links,
            "external_links": self.external_links,
            "clickables": self.clickables,
            "forms": self.forms,
            "inputs": self.inputs,
            "console_errors": self.console_errors,
            "page_errors": self.page_errors,
            "network_requests": self.network_requests,
            "xhr_fetch_requests": self.xhr_fetch_requests,
            "cookies": self.cookies,
            "storage": {
                "localStorage": self.storage.get("localStorage", []),
                "sessionStorage": self.storage.get("sessionStorage", []),
            },
            "redirects": self.redirects,
            "timings": self.timings,
            "metadata": self.metadata,
            "reachable": self.reachable,
            "error": self.error,
            "raw_evidence": self.raw_evidence,
        }
