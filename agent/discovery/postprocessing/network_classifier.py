"""
Classify captured network data and derive grouped QA-friendly summaries.
"""

from __future__ import annotations

from urllib.parse import urlparse


KNOWN_PROVIDER_PATTERNS = [
    ("Google Analytics", ("google-analytics.com", "www.google-analytics.com", "region1.google-analytics.com"), "analytics", "medium", "low"),
    ("Google Tag Manager", ("googletagmanager.com",), "analytics", "medium", "low"),
    ("Google Ads / DoubleClick", ("doubleclick.net",), "advertising", "high", "low"),
    ("YouTube Embed", ("youtube.com", "youtube-nocookie.com", "googlevideo.com", "ytimg.com"), "embedded_video", "medium", "medium"),
    ("Cloudinary", ("cloudinary.com", "res.cloudinary.com"), "media_cdn", "medium", "medium"),
    ("Google Fonts", ("fonts.gstatic.com", "fonts.googleapis.com"), "web_fonts", "low", "low"),
    ("Google Maps", ("maps.googleapis.com", "maps.gstatic.com"), "maps_embed", "medium", "medium"),
    ("GitHub", ("github.com",), "external_community", "low", "low"),
    ("Discord", ("discord.gg", "discord.com"), "external_community", "medium", "low"),
    ("X/Twitter", ("twitter.com", "x.com"), "social", "medium", "low"),
    ("LinkedIn", ("linkedin.com",), "social", "medium", "low"),
    ("Instagram", ("instagram.com",), "social", "medium", "low"),
    ("TikTok", ("tiktok.com",), "social", "medium", "medium"),
    ("Facebook", ("facebook.com", "fbcdn.net"), "social", "high", "medium"),
    ("Spotify", ("spotify.com", "scdn.co"), "embedded_audio", "medium", "medium"),
]


class NetworkClassifier:
    def classify(self, result) -> None:
        target = result.target or {}
        target_url = target.get("final_url") or target.get("url") or result.url
        target_host = urlparse(target_url).netloc
        requests = result.network_requests or []
        classified_requests = [self._classify_request(request, target_host) for request in requests]
        first_party_requests = [item for item in classified_requests if item["party"] == "first_party"]
        third_party_requests = [item for item in classified_requests if item["party"] == "third_party"]
        failed_requests = [
            item
            for item in classified_requests
            if item.get("failure") or self._safe_status_code(item) is not None and self._safe_status_code(item) >= 400
        ]
        failed_requests = [self.normalize_third_party_telemetry_severity(item, source="network_classifier") for item in failed_requests]
        third_party_summary = self._build_party_summary(third_party_requests, target_host, third_party=True)
        first_party_summary = self._build_party_summary(first_party_requests, target_host, third_party=False)

        result.network_capture = {
            **(result.network_capture or {}),
            "requests": classified_requests,
            "xhr_fetch_requests": result.xhr_fetch_requests,
            "failed_requests": failed_requests,
            "third_party_requests": third_party_requests,
            "first_party_requests": first_party_requests,
            "third_party_summary": third_party_summary,
            "first_party_summary": first_party_summary,
            "third_party_domains": sorted({item.get("domain") for item in third_party_requests if item.get("domain")}),
            "first_party_domains": sorted({item.get("domain") for item in first_party_requests if item.get("domain")}),
        }

        api_candidates = self._build_api_candidates(classified_requests, target_host)
        structured_evidence = result.structured_evidence or {}
        result.structured_evidence = {
            **structured_evidence,
            "network_failures": failed_requests,
            "api_candidates": api_candidates,
        }

        raw_findings = self._build_network_findings(failed_requests, third_party_summary)
        result.risk_findings = (result.risk_findings or []) + raw_findings

    def _classify_request(self, request: dict[str, any], target_host: str) -> dict:
        url = request.get("url")
        domain = urlparse(url).netloc if url else None
        party = self._classify_request_party(url, target_host)
        resource_group = self._resource_group_for_request(request)
        provider = self._provider_for_domain(domain)["provider"]
        failure = request.get("failure")
        status = self._safe_status_code(request)
        blocking = self._is_blocking_failure(resource_group, party)
        severity = "info"
        reason = "No network issue classified."
        qa_impact = "No obvious QA impact."
        failure_type = "none"

        if failure or (isinstance(status, int) and status >= 400):
            failure_type = "transport_failure" if failure else "http_failure"
            severity, reason, qa_impact = self._network_failure_profile(
                {**request, "domain": domain, "provider": provider},
                party,
                resource_group,
                blocking,
            )

        enriched = dict(request)
        enriched.update(
            {
                "domain": domain,
                "party": party,
                "resource_group": resource_group,
                "blocking": blocking,
                "severity": severity,
                "reason": reason,
                "qa_impact": qa_impact,
                "failure_type": failure_type,
                "provider": provider,
                "initiator": request.get("initiator"),
            }
        )
        return enriched

    def _build_network_findings(self, failed_requests: list[dict], third_party_summary: list[dict]) -> list[dict]:
        findings = []
        for summary in third_party_summary:
            findings.append(
                {
                    "id": f"third-party:{summary['provider']}",
                    "type": "fact",
                    "category": "privacy",
                    "severity": "info",
                    "confidence": 1.0,
                    "title": f"Third-party service detected: {summary['provider']}",
                    "description": f"El discovery detecto integracion con {summary['provider']}.",
                    "evidence": [example.get("url") for example in summary.get("examples", [])[:3]],
                    "impact": "Introduce dependencias externas, posibles implicaciones de privacidad y ruido de observabilidad.",
                    "suggested_next_step": "Separar salud de terceros de la salud de la aplicación first-party.",
                    "provider": summary["provider"],
                    "domain": summary.get("domain"),
                    "occurrence_count": summary.get("request_count", 1),
                    "domains": summary.get("domains", []),
                }
            )

        for request in failed_requests:
            request = self.normalize_third_party_telemetry_severity(request, source="network_classifier")
            findings.append(
                {
                    "id": f"network-failure:{request.get('party')}:{request.get('domain')}:{request.get('resource_group')}:{abs(hash(request.get('url', '')))}",
                    "type": "fact",
                    "category": "network",
                    "severity": request.get("severity", "low"),
                    "confidence": 1.0,
                    "title": "Network request failure detected",
                    "description": request.get("reason"),
                    "evidence": [request.get("url"), request.get("failure"), request.get("qa_impact")],
                    "impact": request.get("qa_impact"),
                    "suggested_next_step": "Revisar si el recurso fallido afecta discovery funcional o es solo telemetría/ruido.",
                    "domain": request.get("domain"),
                    "provider": request.get("provider"),
                    "resource_group": request.get("resource_group"),
                    "occurrence_count": 1,
                    "party": request.get("party"),
                    "failure": request.get("failure"),
                    "failure_type": request.get("failure_type"),
                    "url": request.get("url"),
                    "debug_original_severities": [request.get("severity")],
                    "debug_domains": [request.get("domain")],
                    "debug_providers": [request.get("provider")],
                    "debug_failure_types": [request.get("failure_type")],
                    "debug_source": "network_classifier",
                }
            )
        return findings

    def _build_api_candidates(self, classified_requests: list[dict], target_host: str) -> list[dict]:
        candidates = []
        for request in classified_requests:
            url = request.get("url")
            if not url:
                continue
            reason = None
            if "/api/" in url.lower():
                reason = "request path contains /api/"
            elif request.get("resource_type") in {"xhr", "fetch"} and request.get("party") == "first_party":
                reason = "first-party fetch/xhr request observed from rendered app"
            elif request.get("resource_type") in {"xhr", "fetch"} and request.get("party") == "third_party" and self._looks_like_backend_host(url, target_host):
                reason = "fetch/xhr request to backend-like host triggered by app"
            if reason:
                candidates.append(
                    {
                        "url": url,
                        "method": request.get("method"),
                        "status": request.get("status"),
                        "reason": reason,
                        "party": request.get("party"),
                        "domain": request.get("domain"),
                    }
                )
        return self._dedupe_dicts(candidates, ("url", "method", "status"))

    def _build_party_summary(self, requests: list[dict], target_host: str, third_party: bool) -> list[dict]:
        grouped = {}
        for request in requests:
            domain = request.get("domain")
            provider_info = self._provider_for_domain(domain)
            provider = provider_info["provider"] if third_party else ("First-party" if domain == target_host else domain)
            key = provider if third_party else (provider, domain)
            grouped.setdefault(key, []).append(request)

        summary = []
        for key, group in grouped.items():
            provider = key if third_party else key[0]
            domain = None if third_party else key[1]
            provider_info = self._provider_for_domain(group[0].get("domain"))
            summary.append(
                {
                    "provider": provider,
                    "domain": domain,
                    "domains": sorted({item.get("domain") for item in group if item.get("domain")}),
                    "request_count": len(group),
                    "resource_types": sorted({item.get("resource_type") for item in group if item.get("resource_type")}),
                    "failed_count": len(
                        [
                            item
                            for item in group
                            if item.get("failure")
                            or self._safe_status_code(item) is not None and self._safe_status_code(item) >= 400
                        ]
                    ),
                    "main_purpose": provider_info["purpose"] if third_party else "application_runtime",
                    "privacy_relevance": provider_info["privacy"] if third_party else "medium",
                    "performance_relevance": provider_info["performance"] if third_party else "high",
                    "examples": [{"url": item.get("url"), "resource_type": item.get("resource_type"), "status": item.get("status")} for item in group[:3]],
                }
            )
        summary.sort(key=lambda item: item["request_count"], reverse=True)
        return summary

    def _classify_request_party(self, url: str | None, target_host: str) -> str:
        if not url:
            return "third_party"
        request_host = urlparse(url).netloc
        if not request_host or not target_host:
            return "third_party"
        if request_host == target_host or self._root_domain(request_host) == self._root_domain(target_host):
            return "first_party"
        return "third_party"

    def _resource_group_for_request(self, request: dict) -> str:
        url = (request.get("url") or "").lower()
        resource_type = request.get("resource_type")
        domain = urlparse(url).netloc
        provider = self._provider_for_domain(domain)["provider"]
        if "/api/" in url or resource_type in {"xhr", "fetch"}:
            return "api"
        if "analytics" in provider.lower() or "tag manager" in provider.lower() or "doubleclick" in provider.lower():
            return "analytics"
        if "youtube" in provider.lower():
            return "video_embed"
        if resource_type in {"document", "script", "stylesheet", "image", "font", "media"}:
            return resource_type
        return "unknown"

    def _is_blocking_failure(self, resource_group: str, party: str) -> bool:
        if party == "third_party" and resource_group in {"analytics", "video_embed", "image", "font", "media"}:
            return False
        return resource_group in {"document", "script", "stylesheet", "api"}

    def _network_failure_profile(self, request: dict, party: str, resource_group: str, blocking: bool) -> tuple[str, str, str]:
        status = self._safe_status_code(request)
        url = (request.get("url") or "").lower()
        failure = (request.get("failure") or "").lower()
        provider = request.get("provider") or self._provider_for_domain(request.get("domain")).get("provider")

        if party == "first_party" and resource_group == "document":
            return "critical", "Main first-party document failed.", "La página principal puede no cargar o quedar inutilizable."
        if party == "first_party" and resource_group in {"script", "stylesheet"} and blocking:
            return "critical", "Critical first-party asset failed.", "Puede romper renderizado, navegación o bootstrap del cliente."
        if party == "first_party" and resource_group == "api" and isinstance(status, int) and status >= 500:
            return "high", "First-party API candidate returned 5xx.", "Puede bloquear contenido dinámico o journeys dependientes de backend."
        if party == "first_party" and resource_group == "api" and isinstance(status, int) and status >= 400:
            return "medium", "First-party API candidate returned unexpected 4xx.", "Puede indicar errores funcionales, permisos o contratos rotos."
        if party == "first_party" and any(token in url for token in ("auth", "login", "session", "token")):
            return "high", "Auth-related first-party request failed.", "Puede impedir acceso o discovery de zonas autenticadas."
        if party == "third_party" and self._is_third_party_telemetry_noise(provider, request, status, failure):
            return "info", "Third-party telemetry request was aborted or cancelled.", "Normalmente es ruido de observabilidad sin impacto funcional visible."
        if party == "third_party" and self._is_visible_third_party_runtime_failure(provider, request, resource_group):
            return "low", "Visible third-party embedded resource failed.", "Puede afectar una parte visible de la experiencia, pero no suele romper el core first-party."
        if party == "third_party" and resource_group in {"image", "font", "media", "analytics", "video_embed"}:
            return "low", "Non-critical third-party resource failed.", "Suele afectar más a telemetría, branding o media embebida que al core funcional."
        if party == "third_party":
            return ("medium" if blocking else "low"), "Third-party dependency failed.", "Puede afectar partes visibles o integraciones externas."
        if failure and ("aborted" in failure or "cancel" in failure):
            return "info", "Request aborted during navigation lifecycle.", "A menudo es ruido normal del navegador."
        return ("high" if blocking else "medium", "First-party request failed.", "Puede degradar journeys o carga de contenido de la aplicación.")

    def _safe_status_code(self, item: dict) -> int | None:
        status = item.get("status")
        if isinstance(status, int):
            return status
        try:
            return int(status) if status is not None else None
        except (TypeError, ValueError):
            return None

    def _looks_like_backend_host(self, url: str, target_host: str) -> bool:
        host = urlparse(url).netloc
        if not host or host == target_host:
            return False
        return any(token in host for token in ("api", "backend", "railway.app", "herokuapp.com", "render.com", "vercel.app"))

    def _is_third_party_telemetry_noise(self, provider: str | None, request: dict, status: int | None, failure: str) -> bool:
        if provider not in {
            "Google Analytics",
            "Google Tag Manager",
            "YouTube Embed",
            "Google Ads / DoubleClick",
            "Google Fonts",
            "Google Maps",
        }:
            return False
        url = (request.get("url") or "").lower()
        resource_type = (request.get("resource_type") or "").lower()
        telemetry_tokens = (
            "telemetry",
            "stats",
            "beacon",
            "qoe",
            "playback",
            "log_event",
            "ad_status",
            "generate_204",
            "tracking",
            "collect",
            "pixel",
        )
        if "err_aborted" in failure or "aborted" in failure:
            return True
        if status == 204 and any(token in url for token in telemetry_tokens):
            return True
        if any(token in url for token in telemetry_tokens):
            return True
        if provider == "YouTube Embed" and resource_type in {"xhr", "fetch"} and any(token in url for token in ("stats", "qoe", "playback", "log_event")):
            return True
        return False

    def _is_visible_third_party_runtime_failure(self, provider: str | None, request: dict, resource_group: str) -> bool:
        if provider not in {"YouTube Embed", "Google Maps", "Google Fonts"}:
            return False
        url = (request.get("url") or "").lower()
        resource_type = (request.get("resource_type") or "").lower()
        if provider == "YouTube Embed" and resource_group in {"video_embed", "media"}:
            return not any(token in url for token in ("stats", "qoe", "playback", "log_event", "generate_204"))
        if provider == "Google Maps":
            return resource_type in {"script", "image", "fetch", "xhr"} or resource_group in {"script", "image"}
        if provider == "Google Fonts":
            return resource_type in {"font", "stylesheet"} or resource_group in {"font", "stylesheet"}
        return False

    def normalize_third_party_telemetry_severity(self, item: dict, source: str) -> dict:
        normalized = dict(item)
        if not self._should_force_info_for_telemetry(normalized):
            normalized.setdefault("debug_source", source)
            return normalized
        normalized["severity"] = "info"
        normalized["debug_source"] = source
        normalized.setdefault("debug_original_severities", [item.get("severity")])
        normalized.setdefault("debug_domains", [item.get("domain")])
        normalized.setdefault("debug_providers", [item.get("provider")])
        normalized.setdefault("debug_failure_types", [item.get("failure_type")])
        return normalized

    def _should_force_info_for_telemetry(self, item: dict) -> bool:
        provider = item.get("provider") or self._provider_for_domain(item.get("domain")).get("provider")
        domain = (item.get("domain") or "").lower()
        url = (item.get("url") or item.get("representative_example") or "").lower()
        failure = (item.get("failure") or "").lower()
        evidence_blob = " ".join(str(value).lower() for value in item.get("evidence", []) if value)
        grouped_blob = " ".join(str(value).lower() for value in item.get("grouped_evidence", []) if value)
        blob = " ".join(filter(None, [url, failure, evidence_blob, grouped_blob]))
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
        telemetry_tokens = (
            "net::err_aborted",
            "aborted",
            "telemetry",
            "stats",
            "qoe",
            "playback",
            "log_event",
            "generate_204",
            "collect",
        )
        return any(token in blob for token in telemetry_tokens)

    def _provider_for_domain(self, domain: str | None) -> dict[str, str]:
        if not domain:
            return {"provider": "Unknown", "purpose": "unknown", "privacy": "low", "performance": "low"}
        for provider, patterns, purpose, privacy, performance in KNOWN_PROVIDER_PATTERNS:
            if any(domain.endswith(pattern) for pattern in patterns):
                return {"provider": provider, "purpose": purpose, "privacy": privacy, "performance": performance}
        return {"provider": domain, "purpose": "external_dependency", "privacy": "medium", "performance": "medium"}

    def _root_domain(self, host: str) -> str:
        parts = [part for part in host.split(".") if part]
        return ".".join(parts[-2:]) if len(parts) >= 2 else host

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
