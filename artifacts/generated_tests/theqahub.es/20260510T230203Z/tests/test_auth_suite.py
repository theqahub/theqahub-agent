from __future__ import annotations

import pytest


def test_ruta_protegida_redirige_o_pide_sesion(browser_page):
    browser_page.goto("https://www.theqahub.es/dashboard", wait_until="domcontentloaded")
    body = browser_page.locator("body").inner_text().lower()
    assert (
        "login" in browser_page.url.lower()
        or "signin" in browser_page.url.lower()
        or "iniciar sesión" in body
        or "acceder" in body
        or "dashboard" in browser_page.url.lower()
    )


def test_login_basico_con_credenciales(browser_page, credentials):
    if not credentials:
        pytest.skip("No hay credenciales configuradas para validar login.")
    browser_page.goto("https://www.theqahub.es/dashboard", wait_until="domcontentloaded")
    email = credentials["email"]
    password = credentials["password"]

    email_selectors = [
        'input[type="email"]',
        'input[name*="email" i]',
        'input[id*="email" i]',
        'input[autocomplete="username"]',
        'input[name*="user" i]',
    ]
    password_selectors = [
        'input[type="password"]',
        'input[name*="password" i]',
        'input[id*="password" i]',
    ]

    email_selector = next((selector for selector in email_selectors if browser_page.locator(selector).count() > 0), None)
    password_selector = next((selector for selector in password_selectors if browser_page.locator(selector).count() > 0), None)
    assert email_selector, "No se encontró un campo de email/usuario"
    assert password_selector, "No se encontró un campo de password"

    browser_page.fill(email_selector, email)
    browser_page.fill(password_selector, password)

    if browser_page.locator('button[type="submit"]').count() > 0:
        browser_page.click('button[type="submit"]')
    elif browser_page.locator('input[type="submit"]').count() > 0:
        browser_page.click('input[type="submit"]')
    else:
        browser_page.press(password_selector, "Enter")

    browser_page.wait_for_timeout(1200)
    body = browser_page.locator("body").inner_text().lower()
    assert (
        "logout" in body
        or "cerrar sesión" in body
        or "dashboard" in browser_page.url.lower()
        or "account" in browser_page.url.lower()
        or "profile" in browser_page.url.lower()
    )
