"""
Technical contract for browser discovery drivers.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BrowserDriver(ABC):
    engine_id: str

    @abstractmethod
    async def open(self, url: str) -> None:
        """Open a cold URL and collect discovery data."""

    @abstractmethod
    async def close(self) -> None:
        """Release runtime resources."""

    @abstractmethod
    async def login(self, email: str, password: str, login_url: str) -> dict[str, Any]:
        """Intentar autenticarse usando credenciales de test y devolver el resultado."""

    @abstractmethod
    async def discover_authenticated_area(self, candidate_urls: list[str]) -> dict[str, Any]:
        """Explorar superficies privadas tras un login exitoso sin mezclarlo con la zona publica."""

    @abstractmethod
    async def get_page_snapshot(self) -> dict[str, Any]:
        """Return a rendered page snapshot summary."""

    @abstractmethod
    async def get_title(self) -> str | None:
        """Return the page title of the seed page."""

    @abstractmethod
    async def get_final_url(self) -> str | None:
        """Return the final URL after redirects."""

    @abstractmethod
    async def get_internal_links(self) -> list[dict[str, Any]]:
        """Return visible internal links discovered by the driver."""

    @abstractmethod
    async def get_external_links(self) -> list[dict[str, Any]]:
        """Return visible external links discovered by the driver."""

    @abstractmethod
    async def get_clickables(self) -> list[dict[str, Any]]:
        """Return visible clickable elements."""

    @abstractmethod
    async def get_forms(self) -> list[dict[str, Any]]:
        """Return visible forms without submitting them."""

    @abstractmethod
    async def get_inputs(self) -> list[dict[str, Any]]:
        """Return visible input controls."""

    @abstractmethod
    async def get_network_requests(self) -> list[dict[str, Any]]:
        """Return network requests captured during discovery."""

    @abstractmethod
    async def get_xhr_fetch_requests(self) -> list[dict[str, Any]]:
        """Return xhr/fetch requests captured during discovery."""

    @abstractmethod
    async def get_console_errors(self) -> list[dict[str, Any]]:
        """Return console runtime errors."""

    @abstractmethod
    async def get_page_errors(self) -> list[dict[str, Any]]:
        """Return page-level runtime errors."""

    @abstractmethod
    async def get_storage_state(self) -> dict[str, list[dict[str, Any]]]:
        """Return browser storage signals."""

    @abstractmethod
    async def get_cookies(self) -> list[dict[str, Any]]:
        """Return cookies available after discovery."""

    @abstractmethod
    async def get_redirect_chain(self) -> list[dict[str, Any]]:
        """Return redirect chain observed from the seed page."""

    @abstractmethod
    async def take_screenshot(self) -> str | None:
        """Capture a screenshot when enabled."""

    @abstractmethod
    async def get_runtime_state(self) -> dict[str, Any]:
        """Return execution status, timings and adapter metadata."""
