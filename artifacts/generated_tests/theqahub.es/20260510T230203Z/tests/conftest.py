"""
Fixtures base para tests generados por TheQAHub Agent.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from playwright.sync_api import Page, sync_playwright


@pytest.fixture(scope="session")
def base_url() -> str:
    """Devuelve la URL base sobre la que se ejecuta la suite."""
    return os.getenv("THEQAHUB_BASE_URL", "https://www.theqahub.es")


@pytest.fixture(scope="session")
def credentials() -> dict[str, str] | None:
    """Devuelve credenciales de test desde variables de entorno si existen."""
    email = os.getenv("THEQAHUB_TEST_EMAIL")
    password = os.getenv("THEQAHUB_TEST_PASSWORD")
    if email and password:
        return {"email": email, "password": password}
    return None


@pytest.fixture(scope="session")
def screenshot_dir() -> Path:
    """Directorio de screenshots para fallos de ejecución."""
    target = Path(os.getenv("THEQAHUB_SCREENSHOT_DIR", "artifacts/generated_tests/theqahub.es/20260510T230203Z/failure_screenshots"))
    target.mkdir(parents=True, exist_ok=True)
    return target


@pytest.fixture(scope="session")
def browser():
    """Arranca Chromium para toda la sesión de pytest."""
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        yield browser
        browser.close()


@pytest.fixture()
def browser_page(browser):
    """Crea una página aislada por test."""
    context = browser.new_context()
    page = context.new_page()
    yield page
    context.close()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Captura screenshot al fallar un test que use la fixture browser_page."""
    outcome = yield
    report = outcome.get_result()
    if report.when != "call" or not report.failed:
        return
    page = item.funcargs.get("browser_page")
    screenshot_dir = item.funcargs.get("screenshot_dir")
    if not page or not isinstance(page, Page) or not screenshot_dir:
        return
    screenshot_path = screenshot_dir / f"{item.name}.png"
    try:
        page.screenshot(path=str(screenshot_path), full_page=True)
    except Exception:
        pass
