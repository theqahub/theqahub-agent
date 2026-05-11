"""
Deduplicate and group risk findings for browser discovery.
"""

from __future__ import annotations


class RiskDeduplicator:
    def deduplicate(self, findings: list[dict]) -> list[dict]:
        grouped: dict[tuple, list[dict]] = {}
        for finding in findings:
            key = (
                finding.get("category"),
                finding.get("severity"),
                finding.get("title"),
                finding.get("provider"),
                finding.get("resource_group"),
                finding.get("domain"),
            )
            grouped.setdefault(key, []).append(finding)

        deduped = []
        for group in grouped.values():
            if len(group) == 1:
                single = dict(group[0])
                if single.get("category") == "network":
                    single.setdefault("debug_original_severities", [single.get("severity")])
                    single.setdefault("debug_domains", [single.get("domain")])
                    single.setdefault("debug_providers", [single.get("provider")])
                    single.setdefault("debug_failure_types", [single.get("failure_type")])
                    single["debug_source"] = "risk_deduplicator"
                deduped.append(single)
                continue

            sample = group[0]
            affected_urls = []
            affected_domains = sorted({item.get("domain") for item in group if item.get("domain")})
            providers = sorted({item.get("provider") for item in group if item.get("provider")})
            grouped_evidence = []
            for item in group:
                grouped_evidence.extend(item.get("evidence", []))
                for evidence in item.get("evidence", []):
                    if isinstance(evidence, str) and evidence.startswith("http"):
                        affected_urls.append(evidence)

            occurrence_count = len(group)
            title = sample.get("title", "Finding")
            if sample.get("category") == "network":
                if self._is_telemetry_network_group(sample, grouped_evidence):
                    title = f"{occurrence_count} telemetry request failures detected for {sample.get('provider') or sample.get('domain') or 'third-party telemetry'}"
                else:
                    title = f"{occurrence_count} request failures detected for {sample.get('domain') or sample.get('resource_group') or 'network'}"

            deduped.append(
                {
                    **sample,
                    "id": f"{sample.get('category')}:{sample.get('resource_group')}:{sample.get('domain') or 'mixed'}:{occurrence_count}",
                    "title": title,
                    "description": self._grouped_description(sample, occurrence_count, grouped_evidence),
                    "occurrence_count": occurrence_count,
                    "grouped_evidence": grouped_evidence[:20],
                    "affected_urls": sorted(set(affected_urls))[:20],
                    "affected_domains": affected_domains,
                    "providers": providers,
                    "representative_example": group[0].get("evidence", [None])[0],
                    "debug_original_severities": [item.get("severity") for item in group],
                    "debug_domains": [item.get("domain") for item in group if item.get("domain")],
                    "debug_providers": [item.get("provider") for item in group if item.get("provider")],
                    "debug_failure_types": [item.get("failure_type") for item in group if item.get("failure_type")],
                    "debug_source": "risk_deduplicator",
                }
            )

        deduped.sort(key=lambda item: self._severity_rank(item.get("severity", "info")), reverse=True)
        return deduped

    def _grouped_description(self, sample: dict, occurrence_count: int, grouped_evidence: list) -> str:
        if sample.get("category") == "network":
            if self._is_telemetry_network_group(sample, grouped_evidence):
                return f"{occurrence_count} telemetry-oriented third-party requests were aborted or cancelled during discovery."
            if sample.get("party") == "third_party":
                return f"Several non-blocking third-party {sample.get('resource_group')} requests failed or were aborted during discovery."
            return f"{occurrence_count} first-party {sample.get('resource_group')} request failures were detected during discovery."
        return sample.get("description")

    def _is_telemetry_network_group(self, sample: dict, grouped_evidence: list) -> bool:
        provider = sample.get("provider")
        domain = sample.get("domain")
        blob = " ".join(str(value).lower() for value in grouped_evidence if value)
        if provider not in {"Google Analytics", "YouTube Embed"} and domain not in {
            "region1.google-analytics.com",
            "google-analytics.com",
            "www.google-analytics.com",
            "www.youtube-nocookie.com",
            "youtube-nocookie.com",
            "youtube.com",
            "googlevideo.com",
            "ytimg.com",
        }:
            return False
        return any(token in blob for token in ("aborted", "telemetry", "stats", "qoe", "playback", "log_event", "generate_204", "collect"))

    def _severity_rank(self, severity: str) -> int:
        return {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}.get(severity, 0)
