from __future__ import annotations

from urllib.parse import urlparse


def test_homepage_carga_y_responde(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    assert browser_page.url.startswith("http")
    assert browser_page.title() is not None


def test_landing_renderiza_contenido_visible(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    body_text = browser_page.locator("body").inner_text().strip()
    assert len(body_text) > 0
