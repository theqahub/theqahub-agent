"""
Infer navigation flows from captured discovery facts.
"""

from __future__ import annotations

from urllib.parse import urlparse


class FlowInference:
    def infer(self, result) -> list[dict]:
        target = result.target or {}
        target_url = target.get("final_url") or target.get("url") or result.url
        internal_links = result.internal_links or []
        external_links = result.external_links or []
        clickables = result.clickables or []
        forms = result.forms or []
        api_candidates = (result.structured_evidence or {}).get("api_candidates", [])

        flows = []
        home_step = {"label": "Home", "url": target_url}

        public_links = [link for link in internal_links if any(token in ((link.get("text") or "") + " " + (link.get("url") or "")).lower() for token in ("blog", "about", "sobre", "aprende", "contacto", "contact"))]
        if public_links:
            flows.append({
                "id": "public_content_flow",
                "name": "Public content exploration",
                "type": "public_navigation",
                "confidence": 0.85,
                "steps": [home_step] + [{"label": link.get("text") or self._path_label(link.get("url")), "url": link.get("url")} for link in public_links[:3]],
                "evidence": [link.get("url") for link in public_links[:3]],
                "qa_value": "Useful for smoke and navigation regression testing.",
                "suggested_test_types": ["smoke", "e2e", "visual_regression"],
            })

        auth_links = [link for link in internal_links if any(token in ((link.get("text") or "") + " " + (link.get("url") or "")).lower() for token in ("acceder", "login", "signin", "dashboard", "academy", "academia", "account"))]
        if auth_links:
            flows.append({
                "id": "auth_candidate_flow",
                "name": "Academy/auth candidate flow",
                "type": "auth_candidate_flow",
                "confidence": 0.75,
                "steps": [home_step] + [{"label": link.get("text") or self._path_label(link.get("url")), "url": link.get("url")} for link in auth_links[:3]],
                "evidence": [link.get("url") for link in auth_links[:3]],
                "qa_value": "Useful to prepare authenticated discovery and permission-aware smoke tests.",
                "suggested_test_types": ["auth_flow", "smoke", "e2e"],
            })

        learning_links = [link for link in internal_links if any(token in ((link.get("text") or "") + " " + (link.get("url") or "")).lower() for token in ("aprende", "curso", "video", "roadmap", "test hub", "bugs"))]
        if learning_links:
            flows.append({
                "id": "content_learning_flow",
                "name": "Learning content flow",
                "type": "content_learning_flow",
                "confidence": 0.8,
                "steps": [home_step] + [{"label": link.get("text") or self._path_label(link.get("url")), "url": link.get("url")} for link in learning_links[:3]],
                "evidence": [link.get("url") for link in learning_links[:3]],
                "qa_value": "Good candidate for content smoke, API-backed content validation and accessibility review.",
                "suggested_test_types": ["smoke", "accessibility", "api_contract", "visual_regression"],
            })

        contact_links = [link for link in internal_links if "contact" in ((link.get("text") or "") + " " + (link.get("url") or "")).lower() or "contacto" in ((link.get("text") or "") + " " + (link.get("url") or "")).lower()]
        if contact_links or forms:
            steps = [home_step]
            if contact_links:
                steps.extend({"label": link.get("text") or self._path_label(link.get("url")), "url": link.get("url")} for link in contact_links[:2])
            flows.append({
                "id": "contact_flow",
                "name": "Contact form flow",
                "type": "contact_flow",
                "confidence": 0.72 if forms else 0.6,
                "steps": steps,
                "evidence": [link.get("url") for link in contact_links[:2]] + [form.get("action") for form in forms[:1]],
                "qa_value": "Useful for contact journey smoke and form validation preparation.",
                "suggested_test_types": ["form_validation", "smoke", "accessibility"],
            })

        download_clickables = [item for item in clickables if any(token in ((item.get("text") or "") + " " + (item.get("href") or "")).lower() for token in ("descargar", "download", ".pdf", "roadmap"))]
        if download_clickables:
            flows.append({
                "id": "resource_download_flow",
                "name": "Resource download flow",
                "type": "resource_download_flow",
                "confidence": 0.68,
                "steps": [home_step] + [{"label": item.get("text") or self._path_label(item.get("href")), "url": item.get("href")} for item in download_clickables[:2]],
                "evidence": [item.get("href") for item in download_clickables[:2]],
                "qa_value": "Useful for verifying downloadable resources and asset availability.",
                "suggested_test_types": ["smoke", "visual_regression"],
            })

        community_links = [link for link in external_links if any(token in (link.get("url") or "").lower() for token in ("discord", "youtube", "twitch", "github", "linkedin", "twitter", "x.com", "instagram"))]
        if community_links:
            flows.append({
                "id": "external_community_flow",
                "name": "External community flow",
                "type": "external_community_flow",
                "confidence": 0.82,
                "steps": [home_step] + [{"label": link.get("text") or self._path_label(link.get("url")), "url": link.get("url")} for link in community_links[:3]],
                "evidence": [link.get("url") for link in community_links[:3]],
                "qa_value": "Useful for validating outbound community and partner navigation.",
                "suggested_test_types": ["smoke", "accessibility"],
            })

        if api_candidates:
            steps = [home_step]
            if internal_links:
                steps.append({"label": internal_links[0].get("text") or self._path_label(internal_links[0].get("url")), "url": internal_links[0].get("url")})
            flows.append({
                "id": "api_backed_content_flow",
                "name": "API-backed content flow",
                "type": "api_backed_content_flow",
                "confidence": 0.78,
                "steps": steps,
                "evidence": [candidate.get("url") for candidate in api_candidates[:3]],
                "qa_value": "Useful for correlating visible content journeys with API-backed data loading.",
                "suggested_test_types": ["api_contract", "smoke", "e2e"],
            })

        return flows

    def _path_label(self, url: str | None) -> str:
        if not url:
            return "Step"
        path = urlparse(url).path.strip("/")
        return path.split("/")[-1].replace("-", " ").replace("_", " ").title() if path else "Home"

