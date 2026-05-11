"""
Playwright adapter for the Browser Discovery Engine.

The adapter owns runtime details for Chromium + Playwright while keeping
the discovery core independent from any specific automation framework.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any, Optional
from urllib.parse import urlparse

from agent.discovery.core.models import DiscoveryOptions
from agent.discovery.ports.browser_driver import BrowserDriver


class PlaywrightBrowserDriver(BrowserDriver):
    engine_id = "playwright"

    def __init__(self, options: Optional[DiscoveryOptions] = None):
        self.options = options or DiscoveryOptions()
        self._playwright = None
        self._browser = None
        self._context = None
        self._authenticated_entry_url: Optional[str] = None
        self._authenticated_discovery: dict[str, Any] = {}
        self._seed_final_url: Optional[str] = None
        self._seed_title: Optional[str] = None
        self._seed_redirects: list[dict[str, Any]] = []
        self._cookies: list[dict[str, Any]] = []
        self._internal_links: list[dict[str, Any]] = []
        self._external_links: list[dict[str, Any]] = []
        self._clickables: list[dict[str, Any]] = []
        self._forms: list[dict[str, Any]] = []
        self._inputs: list[dict[str, Any]] = []
        self._network_requests: list[dict[str, Any]] = []
        self._xhr_fetch_requests: list[dict[str, Any]] = []
        self._console_errors: list[dict[str, Any]] = []
        self._page_errors: list[dict[str, Any]] = []
        self._storage = {"localStorage": [], "sessionStorage": []}
        self._page_snapshot: dict[str, Any] = {}
        self._screenshots: list[dict[str, Any]] = []
        self._timings: dict[str, Any] = {}
        self._metadata: dict[str, Any] = {}
        self._raw_evidence: list[str] = []
        self._reachable = False
        self._error: Optional[str] = None

    async def open(self, url: str) -> None:
        start = time.monotonic()
        self._reset_runtime_state()

        try:
            from playwright.async_api import TimeoutError as PlaywrightTimeoutError
            from playwright.async_api import async_playwright
        except ImportError as exc:
            self._error = {
                "type": "browser_runtime_error",
                "category": "missing_browser",
                "message": "Playwright no esta instalado en el entorno actual.",
                "actionable_hint": "Ejecuta 'pip install playwright' y despues 'python -m playwright install'.",
                "raw_error": str(exc),
            }
            self._raw_evidence.append("browser_runtime_error:missing_browser")
            self._timings["open_ms"] = int((time.monotonic() - start) * 1000)
            return

        self._playwright = await async_playwright().start()

        try:
            self._browser = await self._playwright.chromium.launch(headless=True)
            self._context = await self._browser.new_context(user_agent=self.options.user_agent)

            visited: set[str] = set()
            queue: list[tuple[str, int, str]] = [(self._normalize_url(url), 0, "seed")]
            page_snapshots: list[dict[str, Any]] = []

            while queue and len(page_snapshots) < self.options.max_pages:
                page_url, depth, discovered_via = queue.pop(0)
                if page_url in visited:
                    continue
                visited.add(page_url)

                page_snapshot = await self._capture_page(page_url, depth, discovered_via)
                page_snapshots.append(page_snapshot)
                self._raw_evidence.extend(page_snapshot.get("raw_evidence", []))

                if depth == 0:
                    self._seed_final_url = page_snapshot.get("final_url")
                    self._seed_title = page_snapshot.get("title")
                    self._seed_redirects = page_snapshot.get("redirects", [])
                    if page_snapshot.get("error"):
                        self._error = page_snapshot["error"]

                if page_snapshot.get("reachable"):
                    self._reachable = True

                self._internal_links = self._unique_items(
                    self._internal_links + page_snapshot.get("internal_links", []),
                    ("url", "text"),
                )
                self._external_links = self._unique_items(
                    self._external_links + page_snapshot.get("external_links", []),
                    ("url", "text"),
                )
                self._clickables = self._unique_items(
                    self._clickables + page_snapshot.get("clickables", []),
                    ("tag", "id", "href", "text"),
                )
                self._forms = self._unique_items(
                    self._forms + page_snapshot.get("forms", []),
                    ("action", "method", "id"),
                )
                self._inputs = self._unique_items(
                    self._inputs + page_snapshot.get("inputs", []),
                    ("tag", "type", "name", "id"),
                )
                self._network_requests = self._unique_items(
                    self._network_requests + page_snapshot.get("network_requests", []),
                    ("url", "method", "resource_type", "status"),
                )
                self._xhr_fetch_requests = self._unique_items(
                    self._xhr_fetch_requests + page_snapshot.get("xhr_fetch_requests", []),
                    ("url", "method", "resource_type", "status"),
                )
                self._console_errors = self._unique_items(
                    self._console_errors + page_snapshot.get("console_errors", []),
                    ("type", "text"),
                )
                self._page_errors = self._unique_items(
                    self._page_errors + page_snapshot.get("page_errors", []),
                    ("message",),
                )
                self._storage["localStorage"] = self._unique_items(
                    self._storage["localStorage"] + page_snapshot.get("localStorage", []),
                    ("key", "value"),
                )
                self._storage["sessionStorage"] = self._unique_items(
                    self._storage["sessionStorage"] + page_snapshot.get("sessionStorage", []),
                    ("key", "value"),
                )

                if page_snapshot.get("screenshot"):
                    self._screenshots.append(
                        {"url": page_snapshot.get("final_url"), "path": page_snapshot["screenshot"]}
                    )

                if depth < self.options.depth:
                    for link in page_snapshot.get("internal_links", []):
                        href = link.get("url")
                        if href and href not in visited and not self._queue_contains(queue, href):
                            queue.append((href, depth + 1, page_snapshot.get("final_url") or page_url))

            if self._context:
                self._cookies = self._normalize_cookies(await self._context.cookies())

            self._page_snapshot = {
                "seed_url": self._normalize_url(url),
                "seed_final_url": self._seed_final_url,
                "pages": page_snapshots,
                "screenshots": self._screenshots,
            }
            self._metadata = {
                "depth_limit": self.options.depth,
                "max_pages": self.options.max_pages,
                "screenshots_enabled": self.options.capture_screenshots,
                "discovery_scope": "visible-initial-ui-and-discovered-internal-links",
                "state_policy": "read-only-discovery",
            }
        except PlaywrightTimeoutError as exc:
            self._error = {
                "type": "browser_runtime_error",
                "category": "browser_crash",
                "message": "El browser no completo la discovery dentro del timeout configurado.",
                "actionable_hint": "Reintenta con headless=True, menor profundidad o revisa recursos y latencia del entorno.",
                "raw_error": str(exc),
            }
            self._raw_evidence.append("browser_runtime_error:browser_crash")
        except Exception as exc:
            self._error = self._normalize_browser_runtime_error(exc)
            self._raw_evidence.append(f"browser_runtime_error:{self._error['category']}")
        finally:
            self._timings["open_ms"] = int((time.monotonic() - start) * 1000)

    async def close(self) -> None:
        if self._context is not None:
            await self._context.close()
            self._context = None
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._playwright is not None:
            await self._playwright.stop()
            self._playwright = None

    async def login(self, email: str, password: str, login_url: str) -> dict[str, Any]:
        """
        Intenta autenticarse en una superficie de login detectada automaticamente.
        """
        if self._context is None:
            return {
                "success": False,
                "error": "No hay contexto de browser activo para realizar login.",
                "final_url": None,
                "evidence": [],
            }

        page = await self._context.new_page()
        evidence: list[str] = []
        try:
            await page.goto(login_url, wait_until="domcontentloaded", timeout=self.options.timeout_ms)
            try:
                await page.wait_for_load_state("networkidle", timeout=min(self.options.timeout_ms, 5000))
            except Exception:
                pass
            await page.wait_for_timeout(600)

            email_locators = [
                'input[type="email"]',
                'input[name*="email" i]',
                'input[id*="email" i]',
                'input[autocomplete="username"]',
                'input[name*="user" i]',
                'input[id*="user" i]',
                'input[type="text"]',
            ]
            password_locators = [
                'input[type="password"]',
                'input[name*="password" i]',
                'input[id*="password" i]',
                'input[autocomplete="current-password"]',
            ]

            email_selector = await self._first_visible_selector(page, email_locators)
            password_selector = await self._first_visible_selector(page, password_locators)

            if not email_selector or not password_selector:
                return {
                    "success": False,
                    "error": "No se pudieron identificar de forma fiable los campos de email/password.",
                    "final_url": page.url,
                    "evidence": evidence,
                }

            evidence.append(f"email_field:{email_selector}")
            evidence.append(f"password_field:{password_selector}")

            await page.fill(email_selector, email)
            await page.fill(password_selector, password)

            submit_selector = await self._first_visible_selector(
                page,
                [
                    'button[type="submit"]',
                    'input[type="submit"]',
                    'button:has-text("Sign in")',
                    'button:has-text("Log in")',
                    'button:has-text("Acceder")',
                    'button:has-text("Entrar")',
                    'button:has-text("Iniciar sesión")',
                ],
            )

            if submit_selector:
                evidence.append(f"submit:{submit_selector}")
                await page.click(submit_selector)
            else:
                await page.press(password_selector, "Enter")
                evidence.append("submit:enter_key")

            try:
                await page.wait_for_load_state("networkidle", timeout=min(self.options.timeout_ms, 7000))
            except Exception:
                pass
            await page.wait_for_timeout(1000)

            post_login_url = page.url
            success, success_evidence = await self._detect_login_success(page, login_url)
            evidence.extend(success_evidence)
            if success:
                self._authenticated_entry_url = post_login_url
                self._raw_evidence.append("authenticated_login:success")
            else:
                self._raw_evidence.append("authenticated_login:failed")

            return {
                "success": success,
                "final_url": post_login_url,
                "evidence": evidence,
                "error": None if success else "No se observaron señales claras de login exitoso.",
            }
        except Exception as exc:
            self._raw_evidence.append(f"authenticated_login:error:{str(exc)[:120]}")
            return {
                "success": False,
                "final_url": page.url if page else None,
                "evidence": evidence,
                "error": str(exc),
            }
        finally:
            await page.close()

    async def discover_authenticated_area(self, candidate_urls: list[str]) -> dict[str, Any]:
        """
        Explora rutas privadas candidatas despues del login y devuelve
        la captura separada de la discovery publica.
        """
        if self._context is None:
            return {"pages": [], "reachable": False, "error": "No hay contexto activo.", "raw_evidence": []}

        pages: list[dict[str, Any]] = []
        reachable = False
        raw_evidence: list[str] = []
        aggregated_internal_links: list[dict[str, Any]] = []
        aggregated_clickables: list[dict[str, Any]] = []
        aggregated_forms: list[dict[str, Any]] = []
        aggregated_inputs: list[dict[str, Any]] = []
        aggregated_requests: list[dict[str, Any]] = []
        aggregated_xhr: list[dict[str, Any]] = []
        aggregated_console_errors: list[dict[str, Any]] = []
        aggregated_page_errors: list[dict[str, Any]] = []
        aggregated_storage = {"localStorage": [], "sessionStorage": []}
        aggregated_cookies: list[dict[str, Any]] = []

        urls = [self._authenticated_entry_url] if self._authenticated_entry_url else []
        urls.extend(candidate_urls or [])

        visited: set[str] = set()
        for url in urls:
            normalized = self._normalize_url(url)
            if normalized in visited:
                continue
            visited.add(normalized)
            snapshot = await self._capture_page(normalized, depth=0, discovered_via="authenticated")
            pages.append(snapshot)
            raw_evidence.extend(snapshot.get("raw_evidence", []))
            reachable = reachable or bool(snapshot.get("reachable"))
            aggregated_internal_links = self._unique_items(
                aggregated_internal_links + snapshot.get("internal_links", []),
                ("url", "text"),
            )
            aggregated_clickables = self._unique_items(
                aggregated_clickables + snapshot.get("clickables", []),
                ("tag", "id", "href", "text"),
            )
            aggregated_forms = self._unique_items(
                aggregated_forms + snapshot.get("forms", []),
                ("action", "method", "id"),
            )
            aggregated_inputs = self._unique_items(
                aggregated_inputs + snapshot.get("inputs", []),
                ("tag", "type", "name", "id"),
            )
            aggregated_requests = self._unique_items(
                aggregated_requests + snapshot.get("network_requests", []),
                ("url", "method", "resource_type", "status"),
            )
            aggregated_xhr = self._unique_items(
                aggregated_xhr + snapshot.get("xhr_fetch_requests", []),
                ("url", "method", "resource_type", "status"),
            )
            aggregated_console_errors = self._unique_items(
                aggregated_console_errors + snapshot.get("console_errors", []),
                ("type", "text"),
            )
            aggregated_page_errors = self._unique_items(
                aggregated_page_errors + snapshot.get("page_errors", []),
                ("message",),
            )
            aggregated_storage["localStorage"] = self._unique_items(
                aggregated_storage["localStorage"] + snapshot.get("localStorage", []),
                ("key", "value"),
            )
            aggregated_storage["sessionStorage"] = self._unique_items(
                aggregated_storage["sessionStorage"] + snapshot.get("sessionStorage", []),
                ("key", "value"),
            )
            aggregated_cookies = self._unique_items(
                aggregated_cookies + snapshot.get("cookies", []),
                ("name", "domain", "path"),
            )

        self._authenticated_discovery = {
            "pages": pages,
            "reachable": reachable,
            "raw_evidence": raw_evidence,
            "internal_links": aggregated_internal_links,
            "clickables": aggregated_clickables,
            "forms": aggregated_forms,
            "inputs": aggregated_inputs,
            "network_requests": aggregated_requests,
            "xhr_fetch_requests": aggregated_xhr,
            "console_errors": aggregated_console_errors,
            "page_errors": aggregated_page_errors,
            "storage": aggregated_storage,
            "cookies": aggregated_cookies,
        }
        return self._authenticated_discovery

    async def get_page_snapshot(self) -> dict[str, Any]:
        return self._page_snapshot

    async def get_title(self) -> str | None:
        return self._seed_title

    async def get_final_url(self) -> str | None:
        return self._seed_final_url

    async def get_internal_links(self) -> list[dict[str, Any]]:
        return self._internal_links

    async def get_external_links(self) -> list[dict[str, Any]]:
        return self._external_links

    async def get_clickables(self) -> list[dict[str, Any]]:
        return self._clickables

    async def get_forms(self) -> list[dict[str, Any]]:
        return self._forms

    async def get_inputs(self) -> list[dict[str, Any]]:
        return self._inputs

    async def get_network_requests(self) -> list[dict[str, Any]]:
        return self._network_requests

    async def get_xhr_fetch_requests(self) -> list[dict[str, Any]]:
        return self._xhr_fetch_requests

    async def get_console_errors(self) -> list[dict[str, Any]]:
        return self._console_errors

    async def get_page_errors(self) -> list[dict[str, Any]]:
        return self._page_errors

    async def get_storage_state(self) -> dict[str, list[dict[str, Any]]]:
        return self._storage

    async def get_cookies(self) -> list[dict[str, Any]]:
        return self._cookies

    async def get_redirect_chain(self) -> list[dict[str, Any]]:
        return self._seed_redirects

    async def take_screenshot(self) -> str | None:
        if self._screenshots:
            return self._screenshots[0]["path"]
        return None

    async def get_runtime_state(self) -> dict[str, Any]:
        return {
            "reachable": self._reachable,
            "error": self._error,
            "timings": self._timings,
            "metadata": self._metadata,
            "raw_evidence": self._raw_evidence,
        }

    async def _capture_page(self, url: str, depth: int, discovered_via: str) -> dict[str, Any]:
        page = await self._context.new_page()
        raw_evidence: list[str] = []
        console_errors: list[dict[str, Any]] = []
        page_errors: list[dict[str, Any]] = []
        network_requests: list[dict[str, Any]] = []
        xhr_fetch_requests: list[dict[str, Any]] = []
        request_index: dict[str, dict[str, Any]] = {}

        def on_console(message: Any) -> None:
            if message.type == "error":
                console_errors.append({"type": message.type, "text": message.text})
                raw_evidence.append(f"console_error:{message.text[:200]}")

        def on_page_error(error: Any) -> None:
            page_errors.append({"message": str(error)})
            raw_evidence.append(f"page_error:{str(error)[:200]}")

        def on_request(request: Any) -> None:
            entry = {
                "url": request.url,
                "method": request.method,
                "resource_type": request.resource_type,
                "initiator": request.frame.url if request.frame else None,
                "status": None,
                "failure": None,
            }
            network_requests.append(entry)
            request_index[self._request_key(request)] = entry

        def on_response(response: Any) -> None:
            entry = request_index.get(self._request_key(response.request))
            if entry:
                entry["status"] = response.status
                entry["response_url"] = response.url
            if response.request.resource_type in {"xhr", "fetch"}:
                xhr_fetch_requests.append(
                    {
                        "url": response.url,
                        "method": response.request.method,
                        "status": response.status,
                        "resource_type": response.request.resource_type,
                    }
                )

        def on_request_failed(request: Any) -> None:
            entry = request_index.get(self._request_key(request))
            failure_text = self._safe_failure_text(request) or "request failed"
            if entry:
                entry["failure"] = failure_text
            raw_evidence.append(f"request_failed:{request.url}:{failure_text[:200]}")

        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("request", on_request)
        page.on("response", on_response)
        page.on("requestfailed", on_request_failed)

        snapshot = {
            "url": url,
            "final_url": None,
            "title": None,
            "reachable": False,
            "status_code": None,
            "depth": depth,
            "discovered_via": discovered_via,
            "internal_links": [],
            "external_links": [],
            "clickables": [],
            "forms": [],
            "inputs": [],
            "console_errors": console_errors,
            "page_errors": page_errors,
            "network_requests": network_requests,
            "xhr_fetch_requests": xhr_fetch_requests,
            "localStorage": [],
            "sessionStorage": [],
            "cookies": [],
            "redirects": [],
            "dom": {},
            "screenshot": None,
            "error": None,
            "raw_evidence": raw_evidence,
        }

        try:
            response = await page.goto(url, wait_until="domcontentloaded", timeout=self.options.timeout_ms)
            snapshot["reachable"] = True
            snapshot["status_code"] = response.status if response else None
            snapshot["final_url"] = page.url

            try:
                await page.wait_for_load_state("networkidle", timeout=min(self.options.timeout_ms, 5000))
            except Exception:
                pass
            await page.wait_for_timeout(self.options.wait_after_load_ms)
            try:
                snapshot["title"] = await page.title()
            except Exception:
                snapshot["title"] = None
            raw_evidence.append(f"page_title:{snapshot['title'] or ''}")

            extracted = await page.evaluate(
                """
                () => {
                  const normalize = (value) => (value || '').replace(/\\s+/g, ' ').trim();
                  const isVisible = (el) => {
                    if (!el) return false;
                    const style = window.getComputedStyle(el);
                    if (!style || style.visibility === 'hidden' || style.display === 'none') return false;
                    const rect = el.getBoundingClientRect();
                    return rect.width > 0 && rect.height > 0;
                  };
                  const uniqueBy = (items, keyFn) => {
                    const seen = new Set();
                    return items.filter((item) => {
                      const key = keyFn(item);
                      if (!key || seen.has(key)) return false;
                      seen.add(key);
                      return true;
                    });
                  };
                  const links = Array.from(document.querySelectorAll('a[href]')).map((a) => ({
                    text: normalize(a.innerText),
                    href: a.href || '',
                    target: a.target || null,
                    rel: a.rel || null,
                    visible: isVisible(a),
                  }));
                  const clickables = Array.from(document.querySelectorAll('a[href], button, [role="button"], summary, input[type="button"], input[type="submit"]'))
                    .map((el) => ({
                      tag: el.tagName.toLowerCase(),
                      text: normalize(el.innerText || el.value || el.getAttribute('aria-label')),
                      href: el.href || null,
                      type: el.getAttribute('type'),
                      role: el.getAttribute('role'),
                      id: el.id || null,
                      aria_label: el.getAttribute('aria-label'),
                      disabled: !!el.disabled,
                      visible: isVisible(el),
                    }));
                  const inputs = Array.from(document.querySelectorAll('input, textarea, select')).map((el) => ({
                    tag: el.tagName.toLowerCase(),
                    type: el.getAttribute('type') || el.tagName.toLowerCase(),
                    name: el.getAttribute('name'),
                    id: el.id || null,
                    placeholder: el.getAttribute('placeholder'),
                    required: !!el.required,
                    disabled: !!el.disabled,
                    visible: isVisible(el),
                  }));
                  const forms = Array.from(document.querySelectorAll('form')).map((form) => ({
                    action: form.action || null,
                    method: (form.method || 'get').toLowerCase(),
                    id: form.id || null,
                    name: form.getAttribute('name'),
                    visible: isVisible(form),
                    input_names: Array.from(form.querySelectorAll('input, textarea, select')).map((el) => el.getAttribute('name') || el.id || el.tagName.toLowerCase()),
                  }));
                  const localStorageItems = [];
                  const sessionStorageItems = [];
                  for (let i = 0; i < window.localStorage.length; i += 1) {
                    const key = window.localStorage.key(i);
                    localStorageItems.push({ key, value: window.localStorage.getItem(key) });
                  }
                  for (let i = 0; i < window.sessionStorage.length; i += 1) {
                    const key = window.sessionStorage.key(i);
                    sessionStorageItems.push({ key, value: window.sessionStorage.getItem(key) });
                  }
                  return {
                    html: document.documentElement.outerHTML,
                    bodyText: normalize(document.body ? document.body.innerText : ''),
                    links: uniqueBy(links, (item) => `${item.href}|${item.text}`),
                    clickables: uniqueBy(clickables, (item) => `${item.tag}|${item.id}|${item.href}|${item.text}`),
                    forms,
                    inputs,
                    localStorageItems,
                    sessionStorageItems,
                  };
                }
                """
            )

            snapshot["cookies"] = self._normalize_cookies(await self._context.cookies([page.url]))
            snapshot["redirects"] = self._extract_redirect_chain(response)
            snapshot["internal_links"], snapshot["external_links"] = self._split_links(page.url, extracted["links"])
            snapshot["clickables"] = [item for item in extracted["clickables"] if item["visible"]]
            snapshot["forms"] = [item for item in extracted["forms"] if item["visible"]]
            snapshot["inputs"] = [item for item in extracted["inputs"] if item["visible"]]
            snapshot["localStorage"] = extracted["localStorageItems"]
            snapshot["sessionStorage"] = extracted["sessionStorageItems"]
            snapshot["dom"] = {
                "html_length": len(extracted["html"]),
                "body_text_length": len(extracted["bodyText"]),
                "body_text_excerpt": extracted["bodyText"][:500],
                "clickable_count": len(snapshot["clickables"]),
                "form_count": len(snapshot["forms"]),
                "input_count": len(snapshot["inputs"]),
                "internal_link_count": len(snapshot["internal_links"]),
                "external_link_count": len(snapshot["external_links"]),
            }

            raw_evidence.extend(f"internal_link:{item['url']}" for item in snapshot["internal_links"][:20])
            raw_evidence.extend(f"external_link:{item['url']}" for item in snapshot["external_links"][:20])
            raw_evidence.extend(f"clickable:{item['text']}" for item in snapshot["clickables"][:20] if item.get("text"))
            raw_evidence.extend(f"form:{item['action']}" for item in snapshot["forms"][:20] if item.get("action"))
            raw_evidence.extend(f"storage_key:{item['key']}" for item in snapshot["localStorage"][:20] if item.get("key"))
            raw_evidence.extend(f"storage_key:{item['key']}" for item in snapshot["sessionStorage"][:20] if item.get("key"))

            if self.options.capture_screenshots:
                screenshots_dir = Path(self.options.screenshots_dir)
                screenshots_dir.mkdir(parents=True, exist_ok=True)
                screenshot_path = screenshots_dir / f"{self._safe_filename(page.url)}.png"
                await page.screenshot(path=str(screenshot_path), full_page=True)
                snapshot["screenshot"] = str(screenshot_path)
        except Exception as exc:
            snapshot["error"] = str(exc)
            raw_evidence.append(f"page_capture_error:{str(exc)[:200]}")
        finally:
            await page.close()

        return snapshot

    def _reset_runtime_state(self) -> None:
        self._authenticated_entry_url = None
        self._authenticated_discovery = {}
        self._seed_final_url = None
        self._seed_title = None
        self._seed_redirects = []
        self._cookies = []
        self._internal_links = []
        self._external_links = []
        self._clickables = []
        self._forms = []
        self._inputs = []
        self._network_requests = []
        self._xhr_fetch_requests = []
        self._console_errors = []
        self._page_errors = []
        self._storage = {"localStorage": [], "sessionStorage": []}
        self._page_snapshot = {}
        self._screenshots = []
        self._timings = {}
        self._metadata = {}
        self._raw_evidence = []
        self._reachable = False
        self._error = None

    async def _first_visible_selector(self, page: Any, selectors: list[str]) -> str | None:
        for selector in selectors:
            try:
                locator = page.locator(selector).first
                if await locator.count() and await locator.is_visible():
                    return selector
            except Exception:
                continue
        return None

    async def _detect_login_success(self, page: Any, login_url: str) -> tuple[bool, list[str]]:
        evidence: list[str] = []
        normalized_login_url = login_url.rstrip("/")
        current_url = page.url.rstrip("/")
        if current_url != normalized_login_url:
            evidence.append(f"url_changed:{current_url}")

        success_markers = await page.evaluate(
            """
            () => {
              const text = (document.body?.innerText || '').toLowerCase();
              return {
                hasLogout: /logout|sign out|cerrar sesi[oó]n|salir/.test(text),
                hasDashboard: /dashboard|account|profile|settings|academy|academia/.test(text),
                hasPasswordInput: !!document.querySelector('input[type="password"]'),
              };
            }
            """
        )
        if success_markers.get("hasLogout"):
            evidence.append("logout_marker_detected")
        if success_markers.get("hasDashboard"):
            evidence.append("dashboard_marker_detected")
        if not success_markers.get("hasPasswordInput"):
            evidence.append("password_input_disappeared")

        success = (
            current_url != normalized_login_url
            or success_markers.get("hasLogout")
            or (success_markers.get("hasDashboard") and not success_markers.get("hasPasswordInput"))
        )
        return bool(success), evidence

    def _split_links(
        self, base_url: str, links: list[dict[str, Any]]
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        base_host = urlparse(base_url).netloc
        internal_links: list[dict[str, Any]] = []
        external_links: list[dict[str, Any]] = []

        for link in links:
            href = link.get("href") or ""
            if not link.get("visible"):
                continue
            if not href.startswith(("http://", "https://")):
                continue

            entry = {
                "url": href,
                "text": link.get("text") or "",
                "target": link.get("target"),
                "rel": link.get("rel"),
                "visible": bool(link.get("visible")),
            }
            if urlparse(href).netloc == base_host:
                internal_links.append(entry)
            else:
                external_links.append(entry)

        return (
            self._unique_items(internal_links, ("url", "text")),
            self._unique_items(external_links, ("url", "text")),
        )

    def _extract_redirect_chain(self, response: Any) -> list[dict[str, Any]]:
        if not response:
            return []

        chain: list[Any] = []
        current_request = response.request
        while current_request:
            chain.append(current_request)
            current_request = current_request.redirected_from

        chain.reverse()

        redirects = []
        for previous, current in zip(chain, chain[1:]):
            redirects.append({"from": previous.url, "to": current.url, "status_code": None})
        return self._unique_items(redirects, ("from", "to", "status_code"))

    def _normalize_cookies(self, cookies: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized = []
        for cookie in cookies:
            normalized.append(
                {
                    "name": cookie.get("name"),
                    "value": cookie.get("value"),
                    "domain": cookie.get("domain"),
                    "path": cookie.get("path"),
                    "expires": cookie.get("expires"),
                    "httpOnly": cookie.get("httpOnly"),
                    "secure": cookie.get("secure"),
                    "sameSite": cookie.get("sameSite"),
                }
            )
        return normalized

    def _request_key(self, request: Any) -> str:
        return f"{request.method}:{request.url}:{request.resource_type}"

    def _safe_failure_text(self, request: Any) -> str | None:
        failure = getattr(request, "failure", None)
        if not failure:
            return None
        if isinstance(failure, str):
            return failure
        if isinstance(failure, dict):
            return failure.get("errorText") or failure.get("error_text") or str(failure)
        return getattr(failure, "error_text", None) or getattr(failure, "errorText", None) or str(failure)

    def _normalize_browser_runtime_error(self, exc: Exception) -> dict[str, str]:
        raw_error = str(exc)
        error_lower = raw_error.lower()

        if "operation not permitted" in error_lower or "sandbox_host_linux.cc" in error_lower:
            category = "sandbox"
            message = "Chromium no pudo arrancar por restricciones de permisos o sandbox del entorno."
            actionable_hint = (
                "Ejecuta en un entorno con permisos para Chromium o prueba "
                "chromium.launch(args=['--no-sandbox']) solo en entornos controlados."
            )
        elif "executable doesn't exist" in error_lower or "executable doesn't exist at" in error_lower:
            category = "missing_browser"
            message = "Los browser binaries de Playwright no estan instalados."
            actionable_hint = "Ejecuta python -m playwright install."
        elif "host system is missing dependencies" in error_lower or "install-deps" in error_lower:
            category = "missing_dependencies"
            message = "El sistema no tiene dependencias nativas necesarias para ejecutar Chromium."
            actionable_hint = "Ejecuta python -m playwright install-deps o instala dependencias del sistema."
        elif (
            "browser closed unexpectedly" in error_lower
            or "target page, context or browser has been closed" in error_lower
            or "browser has been closed" in error_lower
        ):
            category = "browser_crash"
            message = "El browser se cerro inesperadamente durante el arranque o la sesion."
            actionable_hint = "Reintenta con headless=True, menor timeout o revisa recursos del entorno."
        else:
            category = "unknown"
            message = "El browser fallo al iniciar o durante la discovery."
            actionable_hint = "Revisa el raw_error y valida dependencias, permisos y binaries del entorno."

        return {
            "type": "browser_runtime_error",
            "category": category,
            "message": message,
            "actionable_hint": actionable_hint,
            "raw_error": raw_error,
        }

    def _queue_contains(self, queue: list[tuple[str, int, str]], url: str) -> bool:
        return any(item[0] == url for item in queue)

    def _unique_items(self, items: list[dict[str, Any]], fields: tuple[str, ...]) -> list[dict[str, Any]]:
        seen: set[str] = set()
        unique: list[dict[str, Any]] = []
        for item in items:
            key = "|".join(json.dumps(item.get(field), ensure_ascii=False, sort_keys=True) for field in fields)
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return unique

    def _normalize_url(self, url: str) -> str:
        value = url.strip()
        if not value.startswith(("http://", "https://")):
            value = "https://" + value
        return value

    def _safe_filename(self, url: str) -> str:
        parsed = urlparse(url)
        base = f"{parsed.netloc}{parsed.path or '/'}"
        sanitized = re.sub(r"[^a-zA-Z0-9._-]+", "_", base).strip("_")
        return sanitized[:180] or "page"
