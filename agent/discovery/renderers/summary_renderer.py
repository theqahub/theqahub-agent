"""
Human-readable summary renderer for Browser Discovery.
"""

from __future__ import annotations

from agent.discovery.renderers.base_renderer import DiscoveryRenderer


class SummaryRenderer(DiscoveryRenderer):
    def render(self, result) -> str:
        target = result.target or {}
        structured_evidence = result.structured_evidence or {}
        inferences = result.inferences or {}
        recommendations = result.recommendations or {}
        risk_findings = result.risk_findings or []
        network_capture = result.network_capture or {}
        navigation_flows = result.navigation_flows or []

        frontend = inferences.get("frontend_framework", {})
        application_type = inferences.get("application_type", {})
        auth_model = inferences.get("auth_model", {})
        api_candidates = structured_evidence.get("api_candidates", [])
        third_party_summary = network_capture.get("third_party_summary", [])
        failed_requests = network_capture.get("failed_requests", [])
        first_party_requests = network_capture.get("first_party_requests", [])
        next_questions = recommendations.get("next_questions", [])
        critical_failures = [item for item in risk_findings if item.get("severity") == "critical"]
        top_findings = self._top_findings(risk_findings)

        lines = [
            "=" * 50,
            "Browser Discovery Summary",
            "=" * 50,
            "",
            "Target:",
            f"- URL: {target.get('url') or result.url}",
            f"- Final URL: {target.get('final_url') or 'No detectada'}",
            f"- Reachable: {'true' if target.get('reachable') else 'false'}",
            f"- Title: {target.get('title') or 'No detectado'}",
            "",
            "Discovery:",
            f"- Internal links: {len(result.internal_links)}",
            f"- Forms: {len(result.forms)}",
            f"- Inputs: {len(result.inputs)}",
            f"- API candidates: {len(api_candidates)}",
            f"- Third-party services: {len(third_party_summary)}",
            f"- Navigation flows: {len(navigation_flows)}",
            "",
            "Inferences:",
            f"- Frontend framework: {self._format_inference(frontend)}",
            f"- Application type: {self._format_inference(application_type)}",
            f"- Auth model: {self._format_inference(auth_model)}",
            "",
            "Network:",
            f"- First-party requests: {len(first_party_requests)}",
            f"- Third-party services: {len(third_party_summary)}",
            f"- Failed requests: {len(failed_requests)}",
            f"- Critical failures: {len(critical_failures)}",
        ]

        if third_party_summary:
            lines.extend(["", "Top Third-party Services:"])
            for service in third_party_summary[:5]:
                failed_suffix = f", {service.get('failed_count', 0)} failed" if service.get("failed_count") else ""
                lines.append(f"- {service.get('provider')}: {service.get('request_count', 0)} requests{failed_suffix}")

        lines.extend(["", "Top Findings:"])
        if top_findings:
            for finding in top_findings:
                title = finding.get("title", "Finding")
                count = finding.get("occurrence_count")
                if count and count > 1:
                    title = f"{title} ({count})"
                lines.append(f"[{finding.get('severity', 'info').upper()}] {title}")
        else:
            lines.append("No prioritized findings.")

        lines.extend(["", "Navigation Flows:"])
        if navigation_flows:
            for flow in navigation_flows[:5]:
                lines.append(f"- {flow.get('name')}")
        else:
            lines.append("No navigation flows inferred.")

        lines.extend(["", "Recommendations:"])
        if next_questions:
            for question in next_questions[:5]:
                lines.append(f"- {question.get('question')}")
        else:
            lines.append("- No additional next questions.")

        browser_runtime_error = (result.runtime_errors or {}).get("browser_runtime_error")
        if browser_runtime_error:
            lines.extend(
                [
                    "",
                    "Runtime Error:",
                    f"- {browser_runtime_error.get('message')}",
                    f"- Hint: {browser_runtime_error.get('actionable_hint')}",
                ]
            )

        return "\n".join(lines)

    def _format_inference(self, inference: dict) -> str:
        value = inference.get("value")
        confidence = inference.get("confidence", 0.0)
        evidence = inference.get("evidence", [])
        if not value or value == "Unknown":
            return "No inferido"
        if evidence:
            return f"{value} ({confidence:.2f}) - evidence: {', '.join(evidence[:2])}"
        return f"{value} ({confidence:.2f})"

    def _top_findings(self, findings: list[dict]) -> list[dict]:
        sorted_findings = sorted(
            findings,
            key=lambda item: (
                self._severity_rank(item.get("severity", "info")),
                item.get("occurrence_count", 1),
            ),
            reverse=True,
        )
        unique = []
        seen = set()
        for finding in sorted_findings:
            key = (
                finding.get("category"),
                finding.get("severity"),
                finding.get("title"),
                finding.get("provider"),
            )
            if key in seen:
                continue
            seen.add(key)
            unique.append(finding)
            if len(unique) == 5:
                break
        return unique

    def _severity_rank(self, severity: str) -> int:
        return {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}.get(severity, 0)
