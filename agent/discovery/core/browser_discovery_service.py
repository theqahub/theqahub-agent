"""
Browser discovery orchestration service.

This service captures runtime/browser facts only.
QA interpretation and enrichment happen in post-processing modules.
"""

from __future__ import annotations

import time
from typing import Any, Optional

from agent.discovery.core.models import BrowserDiscoveryResult, DiscoveryOptions
from agent.discovery.ports.browser_driver import BrowserDriver


class BrowserDiscoveryService:
    def __init__(self, browser_driver: BrowserDriver, options: Optional[DiscoveryOptions] = None):
        self.browser_driver = browser_driver
        self.options = options or DiscoveryOptions()

    async def discover(self, url: str, discovery_context: Optional[dict[str, Any]] = None) -> BrowserDiscoveryResult:
        service_start = time.monotonic()
        discovery_context = discovery_context or {}
        authenticated_discovery: dict[str, Any] = {}

        try:
            await self.browser_driver.open(url)
            runtime_state = await self.browser_driver.get_runtime_state()
            final_url = await self.browser_driver.get_final_url()
            page_snapshot = await self.browser_driver.get_page_snapshot()
            title = await self.browser_driver.get_title()
            internal_links = await self.browser_driver.get_internal_links()
            external_links = await self.browser_driver.get_external_links()
            clickables = await self.browser_driver.get_clickables()
            forms = await self.browser_driver.get_forms()
            inputs = await self.browser_driver.get_inputs()
            network_requests = await self.browser_driver.get_network_requests()
            xhr_fetch_requests = await self.browser_driver.get_xhr_fetch_requests()
            console_errors = await self.browser_driver.get_console_errors()
            page_errors = await self.browser_driver.get_page_errors()
            storage = await self.browser_driver.get_storage_state()
            cookies = await self.browser_driver.get_cookies()
            redirects = await self.browser_driver.get_redirect_chain()
            screenshot = await self.browser_driver.take_screenshot()

            credentials = discovery_context.get("credentials") or {}
            if credentials.get("email") and credentials.get("password"):
                login_url = self._resolve_login_url(
                    target_url=final_url or url,
                    internal_links=internal_links,
                    clickables=clickables,
                    forms=forms,
                    phase1_signals=discovery_context.get("phase1_signals") or {},
                )
                private_urls = self._resolve_private_urls(
                    target_url=final_url or url,
                    internal_links=internal_links,
                    clickables=clickables,
                )
                if login_url:
                    login_result = await self.browser_driver.login(
                        credentials["email"],
                        credentials["password"],
                        login_url,
                    )
                    authenticated_discovery = {
                        "login_attempted": True,
                        "login_url": login_url,
                        "login_result": login_result,
                        "private_route_candidates": private_urls,
                    }
                    if login_result.get("success"):
                        private_discovery = await self.browser_driver.discover_authenticated_area(private_urls)
                        authenticated_discovery.update(private_discovery)
                else:
                    authenticated_discovery = {
                        "login_attempted": False,
                        "reason": "No se detecto una URL de login suficientemente fiable para iniciar discovery autenticado.",
                        "private_route_candidates": private_urls,
                    }
        finally:
            await self.browser_driver.close()

        pages = page_snapshot.get("pages", [])
        seed_page = pages[0] if pages else {}

        rendering_signals = self._build_rendering_signals(
            page_snapshot=page_snapshot,
            clickables=clickables,
            forms=forms,
            inputs=inputs,
            network_requests=network_requests,
        )

        timings = dict(runtime_state.get("timings", {}))
        timings["service_ms"] = int((time.monotonic() - service_start) * 1000)

        metadata = dict(runtime_state.get("metadata", {}))
        metadata.update(
            {
                "pages_visited": len(pages),
                "seed_page_snapshot": seed_page,
                "screenshots": page_snapshot.get("screenshots", []),
                "options": {
                    "depth": self.options.depth,
                    "timeout_ms": self.options.timeout_ms,
                    "capture_screenshots": self.options.capture_screenshots,
                    "max_pages": self.options.max_pages,
                },
                "discovery_context": discovery_context,
            }
        )
        if screenshot:
            metadata["primary_screenshot"] = screenshot

        return BrowserDiscoveryResult(
            url=url,
            engine_used=self.browser_driver.engine_id,
            final_url=final_url,
            title=title,
            rendering_signals=rendering_signals,
            internal_links=internal_links,
            external_links=external_links,
            clickables=clickables,
            forms=forms,
            inputs=inputs,
            console_errors=console_errors,
            page_errors=page_errors,
            network_requests=network_requests,
            xhr_fetch_requests=xhr_fetch_requests,
            cookies=cookies,
            storage={
                "localStorage": storage.get("localStorage", []),
                "sessionStorage": storage.get("sessionStorage", []),
            },
            redirects=redirects,
            timings=timings,
            metadata=metadata,
            reachable=bool(runtime_state.get("reachable")),
            error=runtime_state.get("error"),
            raw_evidence=list(runtime_state.get("raw_evidence", [])),
            target={
                "url": url,
                "final_url": final_url,
                "title": title,
                "reachable": bool(runtime_state.get("reachable")),
            },
            runtime_discovery={
                "rendering_signals": rendering_signals,
                "internal_links": internal_links,
                "external_links": external_links,
                "clickables": clickables,
                "forms": forms,
                "inputs": inputs,
                "storage": {
                    "localStorage": storage.get("localStorage", []),
                    "sessionStorage": storage.get("sessionStorage", []),
                },
                "cookies": cookies,
                "redirects": redirects,
            },
            network_capture={
                "requests": network_requests,
                "xhr_fetch_requests": xhr_fetch_requests,
                "failed_requests": [],
                "failed_requests_grouped": [],
                "third_party_requests": [],
                "first_party_requests": [],
                "third_party_summary": [],
                "first_party_summary": [],
                "third_party_domains": [],
                "first_party_domains": [],
            },
            runtime_errors={
                "console_errors": console_errors,
                "page_errors": page_errors,
                "browser_runtime_error": runtime_state.get("error")
                if isinstance(runtime_state.get("error"), dict)
                and runtime_state.get("error", {}).get("type") == "browser_runtime_error"
                else None,
            },
            structured_evidence={
                "internal_links": self._with_source(internal_links, final_url or url),
                "external_links": self._with_source(external_links, final_url or url),
                "clickables": self._with_source(clickables, final_url or url),
                "forms": self._with_source(forms, final_url or url),
                "inputs": self._with_source(inputs, final_url or url),
                "storage_keys": self._build_storage_keys(storage),
                "network_failures": [],
                "api_candidates": [],
                "auth_candidates": [],
            },
            inferences={
                "application_type": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
                "frontend_framework": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
                "auth_model": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
                "risk_hypotheses": [],
            },
            risk_findings=[],
            navigation_flows=[],
            recommendations={
                "engine_resolution": discovery_context.get("engine_resolution", {}),
                "engine_matrix": discovery_context.get("engine_matrix", []),
                "next_questions": [],
            },
            authenticated_discovery=authenticated_discovery,
        )

    def _build_rendering_signals(
        self,
        page_snapshot: dict[str, Any],
        clickables: list[dict[str, Any]],
        forms: list[dict[str, Any]],
        inputs: list[dict[str, Any]],
        network_requests: list[dict[str, Any]],
    ) -> list[str]:
        signals: list[str] = []
        pages = page_snapshot.get("pages", [])
        if pages:
            dom = pages[0].get("dom", {})
            if dom.get("html_length", 0) > 0:
                signals.append(f"rendered_dom_length:{dom['html_length']}")
            if dom.get("body_text_length", 0) > 0:
                signals.append(f"visible_text_length:{dom['body_text_length']}")
            if dom.get("internal_link_count", 0) > 0:
                signals.append(f"visible_internal_links:{dom['internal_link_count']}")
            if dom.get("form_count", 0) > 0:
                signals.append(f"forms_visible:{dom['form_count']}")
        if clickables:
            signals.append(f"clickables_visible:{len(clickables)}")
        if forms:
            signals.append(f"forms_detected:{len(forms)}")
        if inputs:
            signals.append(f"inputs_detected:{len(inputs)}")
        xhr_or_fetch = [request for request in network_requests if request.get("resource_type") in {"xhr", "fetch"}]
        if xhr_or_fetch:
            signals.append(f"xhr_fetch_activity:{len(xhr_or_fetch)}")
        return signals

    def _with_source(self, items: list[dict[str, Any]], source_page: str | None) -> list[dict[str, Any]]:
        return [{**item, "source_page": source_page} for item in items]

    def _build_storage_keys(self, storage: dict[str, list[dict[str, Any]]]) -> list[dict[str, Any]]:
        storage_keys = []
        for storage_name in ("localStorage", "sessionStorage"):
            for item in storage.get(storage_name, []):
                storage_keys.append(
                    {
                        "storage": storage_name,
                        "key": item.get("key"),
                        "value_preview": (item.get("value") or "")[:100],
                    }
                )
        return storage_keys

    def _resolve_login_url(
        self,
        target_url: str,
        internal_links: list[dict[str, Any]],
        clickables: list[dict[str, Any]],
        forms: list[dict[str, Any]],
        phase1_signals: dict[str, Any],
    ) -> str | None:
        login_tokens = ("login", "signin", "sign-in", "auth", "acceder", "account", "cuenta", "academy", "academia")

        for link in internal_links:
            candidate = link.get("url") or ""
            text = ((link.get("text") or "") + " " + candidate).lower()
            if any(token in text for token in login_tokens):
                return candidate

        for item in clickables:
            candidate = item.get("href") or ""
            text = ((item.get("text") or "") + " " + candidate).lower()
            if candidate and any(token in text for token in login_tokens):
                return candidate

        for form in forms:
            action = form.get("action") or ""
            if any(token in action.lower() for token in login_tokens):
                return action

        phase1_auth = (((phase1_signals or {}).get("auth") or {}).get("client_side_signals") or [])
        if any("login route hints" in signal.lower() for signal in phase1_auth):
            return target_url

        return None

    def _resolve_private_urls(
        self,
        target_url: str,
        internal_links: list[dict[str, Any]],
        clickables: list[dict[str, Any]],
    ) -> list[str]:
        private_tokens = ("dashboard", "account", "profile", "settings", "billing", "academy", "academia", "admin")
        candidates: list[str] = []

        for link in internal_links:
            url = link.get("url") or ""
            text = ((link.get("text") or "") + " " + url).lower()
            if url and any(token in text for token in private_tokens):
                candidates.append(url)

        for item in clickables:
            href = item.get("href") or ""
            text = ((item.get("text") or "") + " " + href).lower()
            if href and any(token in text for token in private_tokens):
                candidates.append(href)

        if not candidates:
            candidates.append(target_url)

        seen = set()
        ordered = []
        for candidate in candidates:
            if candidate in seen:
                continue
            seen.add(candidate)
            ordered.append(candidate)
        return ordered[:6]
