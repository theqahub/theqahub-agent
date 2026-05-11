"""
Backward-compatible facade for Browser Discovery Engine.

The actual implementation now lives behind a driver abstraction plus core
service orchestration. Playwright is only the first concrete adapter.
"""

from __future__ import annotations

from typing import Optional

from agent.discovery.adapters.playwright_browser_driver import PlaywrightBrowserDriver
from agent.discovery.core.browser_discovery_service import BrowserDiscoveryService
from agent.discovery.core.models import BrowserDiscoveryResult, DiscoveryOptions


DiscoveryConfig = DiscoveryOptions


async def run_browser_discovery(
    url: str,
    config: Optional[DiscoveryOptions] = None,
) -> BrowserDiscoveryResult:
    options = config or DiscoveryOptions()
    driver = PlaywrightBrowserDriver(options=options)
    service = BrowserDiscoveryService(browser_driver=driver, options=options)
    return await service.discover(url)


def format_discovery_result(result: BrowserDiscoveryResult) -> str:
    if not result.reachable:
        return f"Error: {result.error or 'No se pudo cargar la pagina.'}"

    lines = [
        f"URL analizada:     {result.url}",
        f"URL final:         {result.final_url or result.url}",
        f"Titulo:            {result.title or 'No detectado'}",
        f"Engine usado:      {result.engine_used}",
        f"Links internos:    {len(result.internal_links)}",
        f"Links externos:    {len(result.external_links)}",
        f"Clickables:        {len(result.clickables)}",
        f"Formularios:       {len(result.forms)}",
        f"Inputs:            {len(result.inputs)}",
        f"Console errors:    {len(result.console_errors)}",
        f"Page errors:       {len(result.page_errors)}",
        f"Requests red:      {len(result.network_requests)}",
        f"XHR/Fetch:         {len(result.xhr_fetch_requests)}",
        f"Cookies:           {len(result.cookies)}",
        f"Redirects:         {len(result.redirects)}",
    ]
    return "\n".join(lines)

