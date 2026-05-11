"""
TheQAHub Agent — Fase 1: Reconocimiento HTTP pasivo
---------------------------------------------------
No lanza ningún browser. Solo analiza señales HTTP y del HTML inicial
para inferir arquitectura, framework, superficie de seguridad y riesgos.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx


SECURITY_HEADERS = {
    "content-security-policy": "CSP",
    "strict-transport-security": "HSTS",
    "x-frame-options": "X-Frame-Options",
    "x-content-type-options": "X-Content-Type-Options",
    "referrer-policy": "Referrer-Policy",
    "permissions-policy": "Permissions-Policy",
    "cross-origin-opener-policy": "COOP",
    "cross-origin-resource-policy": "CORP",
}

AUTH_COOKIE_PATTERNS = [
    "session",
    "token",
    "auth",
    "jwt",
    "access",
    "refresh",
    "sid",
    "connect.sid",
    "jsessionid",
    "phpsessid",
    "laravel_session",
    "csrftoken",
    "_session",
]

CLIENT_AUTH_PATTERNS = {
    "localStorage token usage": r"localstorage\.(setitem|getitem)\s*\([^)]*(token|auth|jwt|session|refresh|access)",
    "sessionStorage token usage": r"sessionstorage\.(setitem|getitem)\s*\([^)]*(token|auth|jwt|session|refresh|access)",
    "Bearer token literal": r"authorization['\"]?\s*[:=]\s*['\"]bearer\s+",
    "Auth0 SDK": r"auth0",
    "Firebase Auth": r"firebase(?:/auth|\.auth)",
    "Supabase Auth": r"supabase\.auth",
    "NextAuth": r"next-auth",
    "Clerk": r"@clerk|clerk\.",
    "Okta": r"okta",
    "Login route hints": r"['\"/](login|signin|sign-in|auth|oauth|register|signup)['\"]",
}

BACKEND_SIGNALS = {
    "Node/Express": ["x-powered-by: express", "connect.sid"],
    "Django": ["csrftoken", "django", "wsgi"],
    "Laravel": ["laravel_session", "x-powered-by: php"],
    "Rails": ["_session_id", "phusion", "passenger"],
    "FastAPI": ["fastapi", "uvicorn", "starlette"],
    "Vercel": ["x-vercel", "server: vercel"],
    "Cloudflare": ["cf-ray", "server: cloudflare"],
    "Netlify": ["x-nf-request-id", "server: netlify"],
}


@dataclass
class ReconResult:
    url: str
    reachable: bool
    final_url: Optional[str] = None
    response_time_ms: int = 0
    status_code: int = 0
    error: Optional[str] = None
    content_type: Optional[str] = None
    server_header: Optional[str] = None

    # Tipo de rendering
    rendering_type: str = "unknown"
    rendering_confidence: float = 0.0
    rendering_signals: list[str] = field(default_factory=list)
    is_spa: bool = False
    is_ssr: bool = False
    is_static: bool = False

    # Stack detectado
    frontend_framework: Optional[str] = None
    frontend_framework_confidence: str = "low"
    frontend_signals: list[str] = field(default_factory=list)
    frontend_build_tool: Optional[str] = None
    frontend_build_tool_signals: list[str] = field(default_factory=list)
    backend_hints: list[str] = field(default_factory=list)

    # Autenticacion
    has_auth_cookies: bool = False
    auth_cookie_names: list[str] = field(default_factory=list)
    initial_cookie_names: list[str] = field(default_factory=list)
    initial_cookie_details: list[dict[str, Any]] = field(default_factory=list)
    uses_local_storage_auth: bool = False
    auth_client_side_signals: list[str] = field(default_factory=list)

    # Seguridad
    has_https: bool = False
    security_headers_present: list[str] = field(default_factory=list)
    security_headers_missing: list[str] = field(default_factory=list)
    has_csp: bool = False
    has_cors: bool = False
    cors_origin: Optional[str] = None
    cors_credentials: Optional[bool] = None
    cors_vary_origin: bool = False

    # Contenido
    has_sitemap: bool = False
    sitemap_url: Optional[str] = None
    sitemap_status: int = 0
    has_robots: bool = False
    robots_url: Optional[str] = None
    robots_status: int = 0
    robots_disallow_all: bool = False
    robots_sitemaps: list[str] = field(default_factory=list)
    meta_description: Optional[str] = None
    page_title: Optional[str] = None

    # API hints
    api_base_hints: list[str] = field(default_factory=list)

    # Riesgos detectados en esta fase
    risks: list[dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        security_headers = {
            label: label in self.security_headers_present
            for label in SECURITY_HEADERS.values()
        }
        security_risks = [risk for risk in self.risks if risk["type"] == "security"]
        cors_risks = [risk for risk in self.risks if "cors" in risk["message"].lower()]
        auth_providers = [
            signal
            for signal in self.auth_client_side_signals
            if signal in {"Auth0 SDK", "Firebase Auth", "Supabase Auth", "NextAuth", "Clerk", "Okta"}
        ]
        storage_signals = [
            signal
            for signal in self.auth_client_side_signals
            if "localstorage" in signal.lower() or "sessionstorage" in signal.lower()
        ]
        cookies = [
            {
                "name": detail["name"],
                "domain": detail["domain"],
                "path": detail["path"],
                "secure": detail["secure"],
                "http_only": detail["http_only"],
                "same_site": detail["same_site"],
                "is_auth_cookie": detail["name"] in self.auth_cookie_names,
            }
            for detail in self.initial_cookie_details
        ]
        sitemaps = []
        if self.sitemap_url:
            sitemaps.append(
                {
                    "url": self.sitemap_url,
                    "status_code": self.sitemap_status,
                    "discovered_via": "robots.txt" if self.sitemap_url in self.robots_sitemaps else "default",
                }
            )

        raw_evidence = []
        raw_evidence.extend(f"rendering:{item}" for item in self.rendering_signals)
        raw_evidence.extend(f"frontend:{item}" for item in self.frontend_signals)
        raw_evidence.extend(f"build:{item}" for item in self.frontend_build_tool_signals)
        raw_evidence.extend(f"auth:{item}" for item in self.auth_client_side_signals)
        raw_evidence.extend(f"api:{item}" for item in self.api_base_hints)
        raw_evidence.extend(f"backend:{item}" for item in self.backend_hints)

        return {
            "schema_version": "recon.v1",
            "phase": "http_reconnaissance",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "url": self.url,
            "final_url": self.final_url,
            "status_code": self.status_code,
            "response_time_ms": self.response_time_ms,
            "rendering": {
                "type": self.rendering_type,
                "confidence": self.rendering_confidence,
                "evidence": self.rendering_signals,
            },
            "frontend": {
                "framework": self.frontend_framework,
                "build_tool": self.frontend_build_tool,
                "evidence": self.frontend_signals + self.frontend_build_tool_signals,
            },
            "security": {
                "headers": security_headers,
                "missing_headers": self.security_headers_missing,
                "risks": security_risks,
            },
            "cookies": cookies,
            "cors": {
                "allow_origin": self.cors_origin,
                "allow_credentials": bool(self.cors_credentials),
                "risks": cors_risks,
            },
            "auth_signals": {
                "client_side_auth_possible": bool(self.auth_client_side_signals),
                "providers": auth_providers,
                "storage_signals": storage_signals,
                "evidence": self.auth_client_side_signals,
            },
            "ancillary": {
                "robots": {
                    "url": self.robots_url,
                    "status_code": self.robots_status,
                    "present": self.has_robots,
                    "disallow_all": self.robots_disallow_all,
                },
                "sitemaps": sitemaps,
            },
            "raw_evidence": raw_evidence,
        }


def recon_result_to_phase1_signals(recon: ReconResult) -> dict[str, Any]:
    """
    Convierte un ReconResult al formato estable que consumen el
    EngineSelector y la Fase 2 de browser discovery.

    La salida conserva las senales importantes de rendering, frontend,
    seguridad, auth y contexto operativo para que el pipeline pueda
    tomar decisiones coherentes sin depender de dicts sueltos.
    """
    security_headers = {
        label: label in recon.security_headers_present
        for label in SECURITY_HEADERS.values()
    }
    raw_evidence = []
    raw_evidence.extend(f"rendering:{item}" for item in recon.rendering_signals)
    raw_evidence.extend(f"frontend:{item}" for item in recon.frontend_signals)
    raw_evidence.extend(f"build:{item}" for item in recon.frontend_build_tool_signals)
    raw_evidence.extend(f"backend:{item}" for item in recon.backend_hints)
    raw_evidence.extend(f"auth:{item}" for item in recon.auth_client_side_signals)
    raw_evidence.extend(f"api:{item}" for item in recon.api_base_hints)

    frontend_framework = recon.frontend_framework
    if frontend_framework == "Create React App":
        frontend_framework = "React"

    phase1_signals = {
        "source": "http_reconnaissance",
        "url": recon.url,
        "final_url": recon.final_url or recon.url,
        "reachable": recon.reachable,
        "status_code": recon.status_code,
        "response_time_ms": recon.response_time_ms,
        "rendering": {
            "type": recon.rendering_type,
            "confidence": recon.rendering_confidence,
            "evidence": list(recon.rendering_signals),
            "spa": recon.is_spa,
            "ssr": recon.is_ssr,
            "static": recon.is_static,
        },
        "frontend": {
            "framework": frontend_framework,
            "framework_confidence": recon.frontend_framework_confidence,
            "build_tool": recon.frontend_build_tool,
            "evidence": list(recon.frontend_signals) + list(recon.frontend_build_tool_signals),
        },
        "security": {
            "headers": security_headers,
            "missing_headers": list(recon.security_headers_missing),
            "https": recon.has_https,
            "has_csp": recon.has_csp,
            "cors": {
                "enabled": recon.has_cors,
                "allow_origin": recon.cors_origin,
                "allow_credentials": bool(recon.cors_credentials),
                "vary_origin": recon.cors_vary_origin,
            },
        },
        "auth": {
            "has_auth_cookies": recon.has_auth_cookies,
            "auth_cookie_names": list(recon.auth_cookie_names),
            "initial_cookie_names": list(recon.initial_cookie_names),
            "client_side_auth_possible": bool(recon.auth_client_side_signals),
            "uses_local_storage_auth": recon.uses_local_storage_auth,
            "client_side_signals": list(recon.auth_client_side_signals),
        },
        "content": {
            "title": recon.page_title,
            "meta_description": recon.meta_description,
            "robots_present": recon.has_robots,
            "sitemap_present": recon.has_sitemap,
            "api_hints": list(recon.api_base_hints),
        },
        "metadata": {
            "phase": "http_reconnaissance",
            "final_url": recon.final_url or recon.url,
            "content_type": recon.content_type,
            "server_header": recon.server_header,
            "backend_hints": list(recon.backend_hints),
            "page_title": recon.page_title,
            "meta_description": recon.meta_description,
            "has_https": recon.has_https,
            "modern_ci": bool(
                recon.is_spa
                or recon.frontend_build_tool in {"Vite", "Create React App"}
                or recon.frontend_framework in {"React", "Next.js", "Vue", "Angular", "Nuxt", "Svelte", "Astro"}
            ),
            "needs_cross_browser": False,
            "enterprise_legacy": bool(
                any(hint in {"Rails", "Django", "Laravel"} for hint in recon.backend_hints)
            ),
            "chromium_only": False,
            "needs_low_level_runtime_control": False,
        },
        "risks": list(recon.risks),
        "raw_evidence": raw_evidence,
    }
    return phase1_signals


async def run_recon(url: str) -> ReconResult:
    """
    Punto de entrada. Recibe una URL y devuelve un ReconResult
    con todo lo que podemos inferir sin ejecutar JavaScript.
    """
    normalized_url = _normalize_url(url)
    result = ReconResult(url=normalized_url, reachable=False)

    result.has_https = normalized_url.startswith("https://")
    if not result.has_https:
        _add_risk(
            result,
            "P0",
            "security",
            "La app no usa HTTPS. Todo el trafico viaja en texto plano.",
        )

    async with httpx.AsyncClient(
        follow_redirects=True,
        timeout=15.0,
        headers={"User-Agent": "TheQAHub-Agent/1.0 (reconnaissance)"},
    ) as client:
        try:
            start = time.monotonic()
            response = await client.get(normalized_url)
            result.response_time_ms = int((time.monotonic() - start) * 1000)
            result.reachable = True
            result.status_code = response.status_code
            result.final_url = str(response.url)
            result.content_type = response.headers.get("content-type")
            result.server_header = response.headers.get("server")
        except httpx.ConnectError:
            result.error = "No se puede conectar con el servidor."
            return result
        except httpx.TimeoutException:
            result.error = "Timeout: el servidor tardo mas de 15 segundos en responder."
            return result
        except Exception as exc:
            result.error = str(exc)
            return result

        if result.status_code >= 400:
            _add_risk(
                result,
                "P0",
                "availability",
                f"La URL devuelve HTTP {result.status_code}.",
            )

        html = response.text if _looks_like_html(response.headers) else ""
        headers = {k.lower(): v for k, v in response.headers.items()}

        _detect_rendering(html, result)
        _detect_frontend(html, result)
        _detect_backend(headers, response, result)
        _detect_auth(html, response, result)
        _detect_security(headers, response, result)
        _detect_content(html, result)
        _detect_performance(result)
        await _check_ancillary(client, result.final_url or normalized_url, result)

    return result


def _detect_rendering(html: str, result: ReconResult) -> None:
    html_lower = html.lower()
    body_html = _extract_body(html)
    visible_text = _visible_text(body_html)
    text_len = len(visible_text)
    script_count = len(re.findall(r"<script\b", html_lower))
    internal_link_count = len(re.findall(r"<a[^>]+href=['\"]/(?!/)", html_lower))

    spa_signals: list[str] = []
    ssr_signals: list[str] = []
    static_signals: list[str] = []

    if re.search(r'id=["\'](root|app)["\']', html_lower):
        spa_signals.append("root container for client app")
    if "__next_data__" in html_lower or "__next" in html_lower or "_next/static" in html_lower:
        ssr_signals.append("Next.js hydration markers")
    if "__nuxt" in html_lower or "_nuxt/" in html_lower:
        ssr_signals.append("Nuxt hydration markers")
    if "astro-island" in html_lower or "_astro/" in html_lower:
        ssr_signals.append("Astro island markers")
    if "ng-server-context" in html_lower:
        ssr_signals.append("Angular SSR markers")
    if "data-server-rendered" in html_lower:
        ssr_signals.append("server-rendered hydration attribute")
    if text_len < 120 and script_count >= 2:
        spa_signals.append("little visible HTML content with multiple scripts")
    if any(token in html_lower for token in ("bundle.js", "main.js", "chunk.js", "/assets/index-", 'type="module"')):
        spa_signals.append("bundled frontend assets")
    if text_len > 500:
        static_signals.append("substantial content in initial HTML")
    if text_len > 500 and internal_link_count >= 3:
        static_signals.append("multiple internal links in server response")
    if text_len > 300 and ssr_signals:
        ssr_signals.append("meaningful pre-rendered body content")
    if text_len > 900 and script_count <= 2 and not ssr_signals:
        static_signals.append("content-heavy page with little client JS")

    spa_score = len(spa_signals)
    ssr_score = len(ssr_signals)
    static_score = len(static_signals)

    if max(spa_score, ssr_score, static_score) == 0:
        result.rendering_type = "unknown"
        result.rendering_confidence = 0.0
        result.rendering_signals = ["No hay suficientes senales en el HTML inicial."]
    elif ssr_score >= spa_score and ssr_score >= static_score:
        result.rendering_type = "ssr"
        result.rendering_confidence = _score_confidence(ssr_score)
        result.rendering_signals = ssr_signals
    elif spa_score >= static_score:
        result.rendering_type = "spa"
        result.rendering_confidence = _score_confidence(spa_score)
        result.rendering_signals = spa_signals
    else:
        result.rendering_type = "static"
        result.rendering_confidence = _score_confidence(static_score)
        result.rendering_signals = static_signals

    result.is_spa = result.rendering_type == "spa"
    result.is_ssr = result.rendering_type == "ssr"
    result.is_static = result.rendering_type == "static"

    if result.is_spa:
        _add_risk(
            result,
            "info",
            "architecture",
            "SPA detectada o muy probable: necesitaremos browser real para descubrir contenido y rutas renderizadas por JS.",
        )


def _detect_frontend(html: str, result: ReconResult) -> None:
    html_lower = html.lower()
    framework_candidates = [
        ("Next.js", ["__next", "__next_data__", "_next/static", "/_next/"], "high"),
        ("Nuxt", ["__nuxt", "_nuxt/", "data-n-head"], "high"),
        ("Vue", ["__vue__", "data-v-", "vue-router", "vue.js", "vue.min.js"], "medium"),
        ("Angular", ["ng-version", "<app-root", "ng-server-context", "zone.js"], "high"),
        ("React", ["react-dom", "data-reactroot", "__react", 'id="root"', 'id="app"'], "medium"),
        ("Svelte", ["__svelte", "svelte", "sveltekit"], "medium"),
        ("Astro", ["astro-island", "_astro/", "astro-view-transitions"], "high"),
    ]
    build_tool_candidates = [
        ("Vite", ["/@vite/client", "vite.svg", "/src/main.", 'type="module"', "/assets/index-"]),
        ("Create React App", ["/static/js/bundle.js", "/static/js/main.", "%public_url%", "react-error-overlay"]),
    ]

    best_match: Optional[tuple[str, list[str], str]] = None
    for framework, signals, confidence in framework_candidates:
        matched = [signal for signal in signals if signal in html_lower]
        if matched and (best_match is None or len(matched) > len(best_match[1])):
            best_match = (framework, matched, confidence)

    if best_match:
        result.frontend_framework = best_match[0]
        result.frontend_signals = best_match[1]
        result.frontend_framework_confidence = best_match[2]

    best_tool: Optional[tuple[str, list[str]]] = None
    for tool_name, signals in build_tool_candidates:
        matched = [signal for signal in signals if signal in html_lower]
        if matched and (best_tool is None or len(matched) > len(best_tool[1])):
            best_tool = (tool_name, matched)

    if best_tool:
        result.frontend_build_tool = best_tool[0]
        result.frontend_build_tool_signals = best_tool[1]


def _detect_backend(headers: dict[str, str], response: httpx.Response, result: ReconResult) -> None:
    headers_str = " ".join(f"{key}: {value}".lower() for key, value in headers.items())
    cookie_names = " ".join(cookie.name.lower() for cookie in response.cookies.jar)
    combined = f"{headers_str} {cookie_names}"

    for tech, signals in BACKEND_SIGNALS.items():
        if any(signal in combined for signal in signals):
            result.backend_hints.append(tech)


def _detect_auth(html: str, response: httpx.Response, result: ReconResult) -> None:
    set_cookie_values = response.headers.get_list("set-cookie")
    result.initial_cookie_names = sorted({cookie.name for cookie in response.cookies.jar})

    auth_cookie_names: list[str] = []
    for cookie in response.cookies.jar:
        details = {
            "name": cookie.name,
            "domain": cookie.domain or "",
            "path": cookie.path or "",
            "secure": bool(cookie.secure),
            "http_only": _cookie_has_flag(cookie.name, set_cookie_values, "httponly"),
            "same_site": _extract_cookie_attribute(cookie.name, set_cookie_values, "samesite"),
        }
        result.initial_cookie_details.append(details)

        if any(pattern in cookie.name.lower() for pattern in AUTH_COOKIE_PATTERNS):
            auth_cookie_names.append(cookie.name)
            if not details["secure"] and result.has_https:
                _add_risk(
                    result,
                    "P1",
                    "security",
                    f"La cookie '{cookie.name}' parece de autenticacion y no marca Secure.",
                )
            if not details["http_only"]:
                _add_risk(
                    result,
                    "P1",
                    "security",
                    f"La cookie '{cookie.name}' parece de autenticacion y no marca HttpOnly.",
                )

    result.auth_cookie_names = sorted(set(auth_cookie_names))
    result.has_auth_cookies = bool(result.auth_cookie_names)

    html_lower = html.lower()
    for label, pattern in CLIENT_AUTH_PATTERNS.items():
        if re.search(pattern, html_lower):
            result.auth_client_side_signals.append(label)

    result.uses_local_storage_auth = any(
        "localstorage" in signal.lower() or "sessionstorage" in signal.lower()
        for signal in result.auth_client_side_signals
    )

    if result.uses_local_storage_auth:
        _add_risk(
            result,
            "P1",
            "security",
            "Hay senales de almacenamiento de tokens en storage del navegador. Si hay XSS, los tokens podrian quedar expuestos.",
        )


def _detect_security(headers: dict[str, str], response: httpx.Response, result: ReconResult) -> None:
    for header_name, label in SECURITY_HEADERS.items():
        if header_name in headers:
            result.security_headers_present.append(label)
        else:
            result.security_headers_missing.append(label)

    result.has_csp = "content-security-policy" in headers
    if not result.has_csp:
        _add_risk(
            result,
            "P1",
            "security",
            "No se detecta Content-Security-Policy. La app es mas vulnerable a ataques XSS.",
        )

    if result.has_https and "strict-transport-security" not in headers:
        _add_risk(
            result,
            "P2",
            "security",
            "La app usa HTTPS pero no anuncia HSTS.",
        )

    cors_origin = headers.get("access-control-allow-origin")
    if cors_origin:
        result.has_cors = True
        result.cors_origin = cors_origin
        result.cors_credentials = headers.get("access-control-allow-credentials", "").lower() == "true"
        result.cors_vary_origin = "origin" in headers.get("vary", "").lower()

        if cors_origin.strip() == "*":
            _add_risk(
                result,
                "P1",
                "security",
                "CORS devuelve '*'. Revisa que no exponga recursos sensibles a cualquier origen.",
            )
        if result.cors_credentials and cors_origin.strip() == "*":
            _add_risk(
                result,
                "P0",
                "security",
                "CORS combina wildcard con credenciales. La configuracion es insegura o inconsistente.",
            )

    if headers.get("x-powered-by"):
        _add_risk(
            result,
            "P2",
            "security",
            f"El servidor expone tecnologia via X-Powered-By: {headers['x-powered-by']}.",
        )

    if response.headers.get("server"):
        _add_risk(
            result,
            "info",
            "fingerprinting",
            f"El header Server expone infraestructura: {response.headers['server']}.",
        )


def _detect_content(html: str, result: ReconResult) -> None:
    title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
    if title_match:
        result.page_title = _normalize_space(title_match.group(1))

    desc_match = re.search(
        r"<meta[^>]+name=[\"']description[\"'][^>]+content=[\"']([^\"']+)[\"']",
        html,
        re.IGNORECASE,
    )
    if desc_match:
        result.meta_description = _normalize_space(desc_match.group(1))

    api_hints = set()
    for absolute_url in re.findall(r"https?://[^\"'\s)]+", html):
        if "/api" in absolute_url.lower():
            api_hints.add(absolute_url.rstrip('",\''))

    for relative_path in re.findall(r"['\"](/(?:api|graphql|v1|v2)/[^\"']*)['\"]", html, re.IGNORECASE):
        api_hints.add(relative_path)

    result.api_base_hints = sorted(api_hints)[:10]


def _detect_performance(result: ReconResult) -> None:
    if result.response_time_ms > 3000:
        _add_risk(
            result,
            "P1",
            "performance",
            f"Respuesta lenta: {result.response_time_ms}ms. El objetivo recomendado es < 1000ms.",
        )
    elif result.response_time_ms > 1000:
        _add_risk(
            result,
            "P2",
            "performance",
            f"Respuesta mejorable: {result.response_time_ms}ms. El objetivo recomendado es < 1000ms.",
        )


async def _check_ancillary(client: httpx.AsyncClient, url: str, result: ReconResult) -> None:
    base = f"{urlparse(url).scheme}://{urlparse(url).netloc}"

    robots_url = urljoin(base, "/robots.txt")
    result.robots_url = robots_url
    try:
        robots_response = await client.get(robots_url, timeout=5.0)
        result.robots_status = robots_response.status_code
        if robots_response.status_code == 200:
            result.has_robots = True
            robots_text = robots_response.text
            result.robots_disallow_all = bool(
                re.search(r"disallow:\s*/\s*$", robots_text, re.IGNORECASE | re.MULTILINE)
            )
            result.robots_sitemaps = [
                line.split(":", 1)[1].strip()
                for line in robots_text.splitlines()
                if line.lower().startswith("sitemap:")
            ]
    except Exception:
        pass

    sitemap_candidates = ["/sitemap.xml"]
    sitemap_candidates.extend(item for item in result.robots_sitemaps if item)

    checked = set()
    for candidate in sitemap_candidates:
        sitemap_url = candidate if candidate.startswith("http") else urljoin(base, candidate)
        if sitemap_url in checked:
            continue
        checked.add(sitemap_url)

        try:
            sitemap_response = await client.get(sitemap_url, timeout=5.0)
            if sitemap_response.status_code == 200:
                result.has_sitemap = True
                result.sitemap_url = sitemap_url
                result.sitemap_status = sitemap_response.status_code
                break
            if result.sitemap_status == 0:
                result.sitemap_status = sitemap_response.status_code
                result.sitemap_url = sitemap_url
        except Exception:
            continue


def _normalize_url(url: str) -> str:
    value = url.strip()
    if not value.startswith(("http://", "https://")):
        value = "https://" + value
    return value


def _looks_like_html(headers: httpx.Headers) -> bool:
    content_type = headers.get("content-type", "").lower()
    return "html" in content_type or content_type == ""


def _extract_body(html: str) -> str:
    match = re.search(r"<body[^>]*>(.*?)</body>", html, re.IGNORECASE | re.DOTALL)
    return match.group(1) if match else html


def _visible_text(html: str) -> str:
    without_scripts = re.sub(r"<script\b[^>]*>.*?</script>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    without_styles = re.sub(r"<style\b[^>]*>.*?</style>", " ", without_scripts, flags=re.IGNORECASE | re.DOTALL)
    without_tags = re.sub(r"<[^>]+>", " ", without_styles)
    return _normalize_space(without_tags)


def _normalize_space(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _score_confidence(score: int) -> float:
    if score <= 0:
        return 0.0
    return min(round(score / 4.0, 2), 1.0)


def _cookie_has_flag(cookie_name: str, set_cookie_values: list[str], flag: str) -> bool:
    cookie_name_lower = cookie_name.lower()
    flag_lower = flag.lower()
    for header_value in set_cookie_values:
        if header_value.lower().startswith(f"{cookie_name_lower}=") and flag_lower in header_value.lower():
            return True
    return False


def _extract_cookie_attribute(cookie_name: str, set_cookie_values: list[str], attribute: str) -> Optional[str]:
    cookie_name_lower = cookie_name.lower()
    pattern = re.compile(rf"{attribute}=([^;]+)", re.IGNORECASE)
    for header_value in set_cookie_values:
        if header_value.lower().startswith(f"{cookie_name_lower}="):
            match = pattern.search(header_value)
            if match:
                return match.group(1).strip()
    return None


def _add_risk(result: ReconResult, level: str, risk_type: str, message: str) -> None:
    risk = {"level": level, "type": risk_type, "message": message}
    if risk not in result.risks:
        result.risks.append(risk)


def format_result(result: ReconResult) -> str:
    if not result.reachable:
        return f"Error: {result.error}"

    auth_summary = "No detectadas"
    if result.has_auth_cookies:
        auth_summary = f"Cookies: {', '.join(result.auth_cookie_names)}"
    elif result.auth_client_side_signals:
        auth_summary = "Client-side: " + ", ".join(result.auth_client_side_signals)

    cors_summary = "No detectado"
    if result.has_cors:
        credentials = "con credenciales" if result.cors_credentials else "sin credenciales"
        cors_summary = f"{result.cors_origin} ({credentials})"

    lines = [
        f"URL analizada:     {result.url}",
        f"URL final:         {result.final_url or result.url}",
        f"Estado HTTP:       {result.status_code}",
        f"Tiempo respuesta:  {result.response_time_ms}ms",
        f"Content-Type:      {result.content_type or 'No detectado'}",
        f"HTTPS:             {'Si' if result.has_https else 'NO'}",
        f"Tipo de app:       {result.rendering_type.upper() if result.rendering_type != 'unknown' else 'Indeterminado'}",
        f"Senales render:    {', '.join(result.rendering_signals) or 'No detectadas'}",
        f"Framework front:   {result.frontend_framework or 'No detectado'} ({result.frontend_framework_confidence})",
        f"Senales front:     {', '.join(result.frontend_signals) or 'No detectadas'}",
        f"Build tool:        {result.frontend_build_tool or 'No detectado'}",
        f"Senales build:     {', '.join(result.frontend_build_tool_signals) or 'No detectadas'}",
        f"Backend hints:     {', '.join(result.backend_hints) or 'No detectado'}",
        f"Cookies iniciales: {', '.join(result.initial_cookie_names) or 'Ninguna'}",
        f"Auth inicial:      {auth_summary}",
        f"Headers seg.:      {', '.join(result.security_headers_present) or 'Ninguno'}",
        f"Headers faltan:    {', '.join(result.security_headers_missing) or 'Ninguno'}",
        f"CORS:              {cors_summary}",
        f"Titulo:            {result.page_title or 'No detectado'}",
        f"Meta description:  {result.meta_description or 'No detectada'}",
        f"API hints:         {', '.join(result.api_base_hints) or 'No detectados'}",
        f"Robots.txt:        {'Si' if result.has_robots else 'No'} ({result.robots_status or 'n/a'})",
        f"Sitemap:           {'Si' if result.has_sitemap else 'No'} ({result.sitemap_status or 'n/a'})",
        "",
        f"Riesgos detectados ({len(result.risks)}):",
    ]

    for risk in result.risks:
        lines.append(f"  [{risk['level']}] {risk['type'].upper()}: {risk['message']}")

    return "\n".join(lines)
