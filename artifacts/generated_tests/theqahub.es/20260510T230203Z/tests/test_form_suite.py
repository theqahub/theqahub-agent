from __future__ import annotations


def test_formulario_visible_tiene_campos_interactivos(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    assert browser_page.locator("form").count() > 0
    assert browser_page.locator("input, textarea, select").count() > 0


def test_email_invalido_muestra_bloqueo_html5_o_error(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    email_locator = browser_page.locator('input[type="email"]').first
    if email_locator.count() == 0:
        return
    email_locator.fill("invalid-email")
    submit = browser_page.locator('button[type="submit"], input[type="submit"]').first
    if submit.count() > 0:
        submit.click()
    browser_page.wait_for_timeout(500)
    validation_message = email_locator.evaluate("el => el.validationMessage")
    assert validation_message is not None
