"""
Post-processing pipeline that enriches raw browser discovery with QA heuristics.
"""

from __future__ import annotations

from urllib.parse import urlparse

from agent.discovery.postprocessing.flow_inference import FlowInference
from agent.discovery.postprocessing.framework_inference import FrameworkInference
from agent.discovery.postprocessing.llm_analyzer import LLMAnalysisResult, LLMAnalyzer
from agent.discovery.postprocessing.network_classifier import NetworkClassifier
from agent.discovery.postprocessing.recommendations_builder import RecommendationsBuilder
from agent.discovery.postprocessing.risk_deduplicator import RiskDeduplicator


class DiscoveryPostProcessor:
    def __init__(self):
        self.network_classifier = NetworkClassifier()
        self.framework_inference = FrameworkInference()
        self.flow_inference = FlowInference()
        self.risk_deduplicator = RiskDeduplicator()
        self.recommendations_builder = RecommendationsBuilder()
        self.llm_analyzer = LLMAnalyzer()

    async def process(self, result, phase1_signals: dict | None = None):
        phase1_signals = phase1_signals or {}

        self.network_classifier.classify(result)
        result.network_capture["failed_requests"] = [
            self.network_classifier.normalize_third_party_telemetry_severity(item, source="discovery_post_processor:failed_requests")
            for item in (result.network_capture.get("failed_requests") or [])
        ]

        structured_evidence = result.structured_evidence or {}
        auth_candidates = self._build_auth_candidates(result)
        result.structured_evidence = {
            **structured_evidence,
            "auth_candidates": auth_candidates,
        }

        result.inferences = {
            "application_type": self._infer_application_type(result),
            "frontend_framework": self.framework_inference.infer(result, phase1_signals=phase1_signals),
            "auth_model": self._infer_auth_model(result, auth_candidates),
            "risk_hypotheses": self._infer_risk_hypotheses(result, auth_candidates),
        }

        result.navigation_flows = self.flow_inference.infer(result)
        result.risk_findings = (result.risk_findings or []) + self._build_non_network_findings(result, auth_candidates)

        llm_analysis = await self.llm_analyzer.analyze(result, phase1_signals=phase1_signals)
        if llm_analysis:
            self._apply_llm_analysis(result, llm_analysis)

        result.risk_findings = self.risk_deduplicator.deduplicate(result.risk_findings or [])
        result.risk_findings = [
            self.network_classifier.normalize_third_party_telemetry_severity(item, source="discovery_post_processor:risk_findings")
            if item.get("category") == "network"
            else item
            for item in result.risk_findings
        ]
        result.network_capture["failed_requests_grouped"] = [
            self.network_classifier.normalize_third_party_telemetry_severity(
                finding,
                source="discovery_post_processor:failed_requests_grouped",
            )
            for finding in result.risk_findings
            if finding.get("category") == "network"
        ]
        result.recommendations = self.recommendations_builder.build(result)
        return result

    def _apply_llm_analysis(self, result, llm_analysis: LLMAnalysisResult) -> None:
        metadata = result.metadata or {}
        metadata["llm_analysis"] = llm_analysis.to_dict()
        result.metadata = metadata

        if llm_analysis.framework_detected.confidence >= 0.8 and llm_analysis.framework_detected.value:
            result.inferences["frontend_framework"] = llm_analysis.framework_detected.to_dict()

        if llm_analysis.app_type.confidence >= 0.75 and llm_analysis.app_type.value:
            result.inferences["application_type"] = llm_analysis.app_type.to_dict()

        if llm_analysis.auth_areas:
            auth_evidence = [item.url for item in llm_analysis.auth_areas[:3]]
            auth_confidence = max(item.confidence for item in llm_analysis.auth_areas)
            if auth_confidence >= 0.7:
                result.inferences["auth_model"] = {
                    "value": "possible_authenticated_area",
                    "confidence": round(auth_confidence, 2),
                    "evidence": auth_evidence,
                    "type": "hypothesis",
                }

        llm_flows = [self._llm_flow_to_navigation_flow(item) for item in llm_analysis.critical_flows if item.confidence >= 0.65]
        if llm_flows:
            result.navigation_flows = llm_flows

        llm_risk_findings = [self._llm_risk_to_finding(item) for item in llm_analysis.risks]
        if llm_risk_findings:
            result.risk_findings = (result.risk_findings or []) + llm_risk_findings

    def _llm_flow_to_navigation_flow(self, flow) -> dict:
        return {
            "id": flow.id,
            "name": flow.name,
            "type": "llm_inferred_flow",
            "confidence": round(flow.confidence, 2),
            "steps": flow.steps,
            "evidence": flow.evidence,
            "qa_value": flow.description,
            "suggested_test_types": flow.suggested_test_types,
            "auth_related": flow.auth_related,
        }

    def _llm_risk_to_finding(self, risk) -> dict:
        severity_map = {
            "P0": "high",
            "P1": "medium",
            "P2": "low",
        }
        return {
            "id": risk.id,
            "type": "hypothesis",
            "category": risk.category or "qa",
            "severity": severity_map.get(risk.priority, "low"),
            "confidence": round(risk.confidence, 2),
            "title": risk.title,
            "description": risk.description,
            "evidence": risk.evidence,
            "impact": risk.impact,
            "suggested_next_step": " | ".join(risk.recommended_actions) if risk.recommended_actions else "",
            "resource_group": "llm",
            "domain": None,
            "occurrence_count": 1,
            "priority": risk.priority,
        }

    def _build_auth_candidates(self, result) -> list[dict]:
        target_host = self._target_host(result)
        internal_links = result.internal_links or []
        forms = result.forms or []
        storage = result.storage or {}
        cookies = result.cookies or []
        clickables = result.clickables or []
        candidates = []

        for link in internal_links:
            url = (link.get("url") or "").lower()
            if any(token in url for token in ("/login", "/signin", "/sign-in", "/dashboard", "/account", "/profile", "/academy")):
                candidates.append(
                    {
                        "type": "hypothesis",
                        "category": "auth",
                        "name": "Possible authenticated route",
                        "value": link.get("url"),
                        "confidence": 0.7 if any(token in url for token in ("/dashboard", "/account", "/academy")) else 0.6,
                        "evidence": [f"internal link detected: {link.get('url')}"],
                    }
                )

        for form in forms:
            action = (form.get("action") or "").lower()
            input_names = " ".join(form.get("input_names", [])).lower()
            if any(token in action for token in ("login", "signin", "auth")) or any(
                token in input_names for token in ("password", "email", "username")
            ):
                candidates.append(
                    {
                        "type": "hypothesis",
                        "category": "auth",
                        "name": "Possible authentication form",
                        "value": form.get("action") or "visible form",
                        "confidence": 0.75,
                        "evidence": [f"form action: {form.get('action')}", f"input names: {', '.join(form.get('input_names', []))}"],
                    }
                )

        for cookie in cookies:
            if not self._is_first_party_cookie(cookie, target_host):
                continue
            name = (cookie.get("name") or "").lower()
            if any(token in name for token in ("session", "auth", "token", "jwt")):
                candidates.append(
                    {
                        "type": "fact",
                        "category": "auth",
                        "name": "Authentication-related cookie",
                        "value": cookie.get("name"),
                        "confidence": 1.0,
                        "evidence": [f"cookie detected: {cookie.get('name')}"],
                    }
                )

        for storage_name, items in storage.items():
            for item in items:
                key = (item.get("key") or "").lower()
                if any(token in key for token in ("token", "auth", "session", "jwt", "refresh")):
                    candidates.append(
                        {
                            "type": "fact",
                            "category": "auth",
                            "name": "Authentication-related storage key",
                            "value": item.get("key"),
                            "confidence": 1.0,
                            "evidence": [f"{storage_name} key detected: {item.get('key')}"],
                        }
                    )

        for item in clickables:
            text = ((item.get("text") or "") + " " + (item.get("href") or "")).lower()
            if any(token in text for token in ("acceder", "academia", "academy", "dashboard", "login", "signin", "sign-in")):
                candidates.append(
                    {
                        "type": "hypothesis",
                        "category": "auth",
                        "name": "Possible authenticated entrypoint",
                        "value": item.get("href") or item.get("text"),
                        "confidence": 0.65,
                        "evidence": [f"clickable detected: {item.get('text') or item.get('href')}"],
                    }
                )
        return self._dedupe_dicts(candidates, ("name", "value"))

    def _infer_application_type(self, result) -> dict:
        title = result.title
        target_host = self._target_host(result).lower()
        internal_links = result.internal_links or []
        seed_page = ((result.metadata or {}).get("seed_page_snapshot")) or {}
        dom_excerpt = ((seed_page.get("dom", {}) or {}).get("body_text_excerpt") or "").lower()
        combined_text = " ".join(
            filter(
                None,
                [
                    (title or "").lower(),
                    dom_excerpt,
                    *[(((link.get("text") or "") + " " + (link.get("url") or "")).lower()) for link in internal_links[:20]],
                ],
            )
        )
        signals: list[tuple[str, float]] = []

        if target_host.startswith("www."):
            bare_host = target_host[4:]
        else:
            bare_host = target_host

        if bare_host.startswith("google.") or (
            "google" in combined_text
            and any(token in combined_text for token in ("search", "buscar", "im feeling lucky", "voy a tener suerte", "gmail", "images"))
        ):
            signals.extend(
                [
                    ("search_engine", 0.97),
                    ("hostname and visible text match a search engine", 0.0),
                ]
            )
        elif bare_host.startswith("youtube.") or "youtube" in bare_host:
            signals.extend(
                [
                    ("personalized_video_platform", 0.96),
                    ("hostname matches a video platform and runtime suggests video/content surfaces", 0.0),
                ]
            )
        else:
            scored_candidates: list[tuple[str, float, str]] = []
            if any(token in combined_text for token in ("blog", "learn", "aprende", "curso", "academy", "roadmap", "tutorial", "training", "certification", "lesson")):
                scored_candidates.append(("educational_content_platform", 0.84, "visible text and links suggest learning-oriented content"))
            if any(token in combined_text for token in ("docs", "documentation", "reference", "guides", "api reference")):
                scored_candidates.append(("documentation_portal", 0.82, "visible text suggests documentation or reference content"))
            if any(token in combined_text for token in ("shop", "cart", "checkout", "buy", "price", "product", "store")):
                scored_candidates.append(("ecommerce_site", 0.82, "visible text suggests product browsing or purchase flows"))
            if any(token in combined_text for token in ("news", "article", "latest", "breaking", "editorial")):
                scored_candidates.append(("news_or_media_site", 0.78, "visible text suggests media or editorial content"))
            if any(token in combined_text for token in ("dashboard", "workspace", "account", "settings", "profile", "billing")):
                scored_candidates.append(("web_application_with_account_surfaces", 0.72, "navigation suggests account or workspace surfaces"))
            if any(token in combined_text for token in ("contact", "services", "solutions", "about us", "sobre mi", "about")):
                scored_candidates.append(("marketing_or_corporate_site", 0.7, "visible text suggests a marketing or corporate site"))

            if scored_candidates:
                scored_candidates.sort(key=lambda item: item[1], reverse=True)
                value, confidence, evidence = scored_candidates[0]
                return {
                    "value": value,
                    "confidence": round(confidence, 2),
                    "evidence": [evidence],
                    "type": "hypothesis",
                }

        if signals:
            value, confidence = signals[0]
            evidence = [item[0] for item in signals[1:] if item[0]]
            if not evidence:
                evidence = ["high-confidence hostname and content match"]
            return {
                "value": value,
                "confidence": round(confidence, 2),
                "evidence": evidence,
                "type": "hypothesis",
            }

        generic_evidence = []
        if internal_links:
            generic_evidence.append("navigable internal structure was detected")
        if result.forms:
            generic_evidence.append("interactive surfaces such as forms were detected")
        if result.structured_evidence and result.structured_evidence.get("api_candidates"):
            generic_evidence.append("functional API candidates were detected")

        confidence = 0.52 if generic_evidence else 0.0
        return {
            "value": "general_web_application" if generic_evidence else None,
            "confidence": round(confidence, 2),
            "evidence": generic_evidence,
            "type": "hypothesis",
        }

    def _infer_auth_model(self, result, auth_candidates: list[dict]) -> dict:
        target_host = self._target_host(result)
        cookies = result.cookies or []
        storage = result.storage or {}
        evidence = []
        value = None
        confidence = 0.0
        auth_cookie_names = [
            cookie.get("name")
            for cookie in cookies
            if self._is_first_party_cookie(cookie, target_host)
            and any(token in (cookie.get("name") or "").lower() for token in ("session", "auth", "token", "jwt"))
        ]
        if auth_cookie_names:
            value = "cookie_based_or_hybrid_auth"
            evidence.extend(f"auth-related cookie detected: {name}" for name in auth_cookie_names)
            confidence = 0.8
        storage_keys = [item.get("key") for item in storage.get("localStorage", []) + storage.get("sessionStorage", []) if any(token in (item.get("key") or "").lower() for token in ("token", "auth", "session", "jwt"))]
        if storage_keys:
            value = "client_storage_auth_possible" if not value else "hybrid_auth_possible"
            evidence.extend(f"auth-related storage key detected: {key}" for key in storage_keys)
            confidence = max(confidence, 0.75)
        if not value and auth_candidates:
            value = "possible_authenticated_area"
            for candidate in auth_candidates[:3]:
                evidence.extend(candidate.get("evidence", [])[:1])
            confidence = 0.65
        return {"value": value, "confidence": round(confidence, 2), "evidence": evidence, "type": "hypothesis"}

    def _infer_risk_hypotheses(self, result, auth_candidates: list[dict]) -> list[dict]:
        storage = result.storage or {}
        hypotheses = []
        if auth_candidates:
            hypotheses.append(
                {
                    "value": "private_application_surfaces_not_yet_explored",
                    "confidence": 0.7,
                    "evidence": [candidate.get("value") for candidate in auth_candidates[:3]],
                    "type": "hypothesis",
                }
            )
        for item in storage.get("localStorage", []) + storage.get("sessionStorage", []):
            key = (item.get("key") or "").lower()
            if any(token in key for token in ("token", "auth", "session", "jwt")):
                hypotheses.append(
                    {
                        "value": "client_side_auth_storage_possible",
                        "confidence": 0.8,
                        "evidence": [f"storage key detected: {item.get('key')}"],
                        "type": "hypothesis",
                    }
                )
                break
        return hypotheses

    def _build_non_network_findings(self, result, auth_candidates: list[dict]) -> list[dict]:
        findings = []
        forms = result.forms or []
        storage = result.storage or {}

        if auth_candidates:
            findings.append(
                {
                    "id": "authenticated-route-candidate",
                    "type": "hypothesis",
                    "category": "auth",
                    "severity": "info",
                    "confidence": 0.7,
                    "title": "Possible authenticated area detected",
                    "description": "Hay señales de áreas privadas o flujos de autenticación en el discovery inicial.",
                    "evidence": [candidate.get("evidence", [candidate.get("value")])[0] for candidate in auth_candidates[:3]],
                    "impact": "La app podría tener zonas no exploradas en sesión anónima.",
                    "suggested_next_step": "Solicitar credenciales de test antes de explorar la zona autenticada.",
                }
            )

        for item in storage.get("localStorage", []) + storage.get("sessionStorage", []):
            key = (item.get("key") or "").lower()
            severity = "info"
            category = "privacy"
            if any(token in key for token in ("token", "auth", "session", "jwt")):
                severity = "medium"
                category = "auth"
            findings.append(
                {
                    "id": f"storage-key:{key}",
                    "type": "fact",
                    "category": category,
                    "severity": severity,
                    "confidence": 1.0,
                    "title": "Browser storage key detected",
                    "description": f"Se detectó la clave de storage '{item.get('key')}'.",
                    "evidence": [f"{item.get('key')} in browser storage"],
                    "impact": "La persistencia en storage puede ser irrelevante o sensible según la naturaleza de la clave.",
                    "suggested_next_step": "Clasificar si la clave pertenece a preferencias, tracking o autenticación.",
                    "resource_group": "storage",
                    "domain": None,
                    "occurrence_count": 1,
                }
            )

        for form in forms:
            if not form.get("id") and not form.get("name"):
                findings.append(
                    {
                        "id": f"form-metadata:{form.get('action') or 'form'}",
                        "type": "hypothesis",
                        "category": "maintainability",
                        "severity": "low",
                        "confidence": 0.7,
                        "title": "Form without clear identifier",
                        "description": "Se detectó un formulario visible sin id ni name claros.",
                        "evidence": [form.get("action"), form.get("method")],
                        "impact": "Puede dificultar automatización estable, trazabilidad y accesibilidad técnica.",
                        "suggested_next_step": "Revisar si el formulario tiene atributos identificables o labels suficientes.",
                        "resource_group": "form",
                        "domain": None,
                        "occurrence_count": 1,
                    }
                )
        return findings

    def _dedupe_dicts(self, items: list[dict], keys: tuple[str, ...]) -> list[dict]:
        seen = set()
        unique = []
        for item in items:
            key = tuple(item.get(part) for part in keys)
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def _target_host(self, result) -> str:
        target = result.target or {}
        target_url = target.get("final_url") or target.get("url") or result.url
        return urlparse(target_url).netloc

    def _is_first_party_cookie(self, cookie: dict, target_host: str) -> bool:
        cookie_domain = (cookie.get("domain") or "").lstrip(".").lower()
        target_host = (target_host or "").lower()
        if not cookie_domain or not target_host:
            return True
        return cookie_domain == target_host or self._root_domain(cookie_domain) == self._root_domain(target_host)

    def _root_domain(self, host: str) -> str:
        parts = [part for part in host.split(".") if part]
        return ".".join(parts[-2:]) if len(parts) >= 2 else host
