"""
Generador de tests Playwright Python para TheQAHub Agent.
"""

from __future__ import annotations

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx

from agent.testing.models import GeneratedTestFile, GeneratedTestSuite


class TestGenerator:
    """
    Genera suites de tests Playwright Python a partir del discovery postprocesado.

    Intenta usar un LLM si hay proveedor configurado. Si no existe proveedor o la
    respuesta no es válida, cae a una generación heurística local.
    """

    def __init__(self, artifacts_root: str = "artifacts/generated_tests", timeout_seconds: float = 60.0):
        self.artifacts_root = Path(artifacts_root)
        self.timeout_seconds = timeout_seconds

    async def generate(self, discovery_result, credentials: dict[str, str] | None = None) -> GeneratedTestSuite:
        """
        Genera una suite de tests y la materializa en disco.
        """
        artifacts_dir = self._build_artifacts_dir(discovery_result.url)
        tests_dir = artifacts_dir / "tests"
        tests_dir.mkdir(parents=True, exist_ok=True)

        provider = self._detect_provider()
        generated_files: list[GeneratedTestFile]
        generation_mode = "fallback"
        model: str | None = None
        warnings: list[str] = []

        if provider:
            model = self._detect_model(provider)
            try:
                generated_files = await self._generate_with_llm(
                    discovery_result=discovery_result,
                    artifacts_dir=artifacts_dir,
                    provider=provider,
                    model=model,
                )
                generation_mode = "llm"
            except Exception as exc:
                warnings.append(f"Fallo la generacion LLM y se uso fallback local: {exc}")
                generated_files = self._generate_with_fallback(discovery_result, artifacts_dir)
        else:
            warnings.append("No hay proveedor LLM configurado; se uso generacion heuristica local.")
            generated_files = self._generate_with_fallback(discovery_result, artifacts_dir)

        helper_file = self._build_conftest_file(discovery_result, artifacts_dir)
        all_files = [helper_file, *generated_files]
        self._write_suite_files(artifacts_dir, all_files)

        if not credentials:
            warnings.append("No se aportaron credenciales; los tests autenticados usan fixture con skip seguro.")

        return GeneratedTestSuite(
            framework="playwright-python",
            language="python",
            base_url=(discovery_result.final_url or discovery_result.url or "").rstrip("/"),
            artifacts_dir=str(artifacts_dir),
            suggested_command=f"{os.sys.executable} -m pytest -q {tests_dir}",
            generation_mode=generation_mode,
            files=all_files,
            warnings=warnings,
            provider=provider,
            model=model,
        )

    async def _generate_with_llm(
        self,
        discovery_result,
        artifacts_dir: Path,
        provider: str,
        model: str,
    ) -> list[GeneratedTestFile]:
        """
        Genera archivos de tests llamando a un LLM externo.
        """
        prompt = self._build_llm_prompt(discovery_result)
        raw_text = await self._call_provider(provider, model, prompt)
        payload = self._extract_json(raw_text)
        files = payload.get("test_files") or []
        generated: list[GeneratedTestFile] = []
        for index, item in enumerate(files):
            file_name = item.get("file_name") or f"test_generated_{index + 1}.py"
            if not file_name.startswith("test_"):
                file_name = f"test_{file_name}"
            if not file_name.endswith(".py"):
                file_name += ".py"
            code = self._clean_code(item.get("code") or "")
            test_names = self._extract_test_names(code)
            if not code or not test_names:
                continue
            generated.append(
                GeneratedTestFile(
                    file_name=file_name,
                    relative_path=f"tests/{file_name}",
                    suite_name=item.get("suite_name") or f"Generated suite {index + 1}",
                    description=item.get("description") or "Test suite generada por LLM.",
                    content=code,
                    test_names=test_names,
                )
            )
        if not generated:
            raise ValueError("El LLM no devolvio archivos de test utilizables.")
        return generated

    def _generate_with_fallback(self, discovery_result, artifacts_dir: Path) -> list[GeneratedTestFile]:
        """
        Genera una suite local mínima pero ejecutable cuando no hay LLM.
        """
        files: list[GeneratedTestFile] = []
        smoke_tests = self._build_smoke_tests(discovery_result)
        files.append(
            GeneratedTestFile(
                file_name="test_smoke_suite.py",
                relative_path="tests/test_smoke_suite.py",
                suite_name="Smoke Suite",
                description="Suite base de smoke y navegación generada heurísticamente.",
                content=smoke_tests,
                test_names=self._extract_test_names(smoke_tests),
            )
        )

        auth_candidates = ((discovery_result.structured_evidence or {}).get("auth_candidates") or [])
        auth_routes = [item.get("value") for item in auth_candidates if item.get("value")]
        if auth_routes:
            auth_tests = self._build_auth_tests(discovery_result, auth_routes[:2])
            files.append(
                GeneratedTestFile(
                    file_name="test_auth_suite.py",
                    relative_path="tests/test_auth_suite.py",
                    suite_name="Auth Suite",
                    description="Suite de acceso protegido y login generada heurísticamente.",
                    content=auth_tests,
                    test_names=self._extract_test_names(auth_tests),
                )
            )

        forms = discovery_result.forms or []
        email_inputs = [
            item for item in (discovery_result.inputs or []) if (item.get("type") or "").lower() == "email"
        ]
        if forms and email_inputs:
            form_tests = self._build_form_tests(discovery_result)
            files.append(
                GeneratedTestFile(
                    file_name="test_form_suite.py",
                    relative_path="tests/test_form_suite.py",
                    suite_name="Form Validation Suite",
                    description="Suite de validación ligera de formularios generada heurísticamente.",
                    content=form_tests,
                    test_names=self._extract_test_names(form_tests),
                )
            )

        return files

    def _build_llm_prompt(self, discovery_result) -> str:
        """
        Construye el prompt estructurado para la generación de tests.
        """
        relevant_payload = {
            "target": discovery_result.target,
            "inferences": discovery_result.inferences,
            "navigation_flows": discovery_result.navigation_flows,
            "forms": discovery_result.forms,
            "inputs": discovery_result.inputs,
            "internal_links": discovery_result.internal_links[:15],
            "structured_evidence": discovery_result.structured_evidence,
            "risk_findings": discovery_result.risk_findings,
            "recommendations": discovery_result.recommendations,
            "authenticated_discovery": discovery_result.authenticated_discovery,
        }
        response_schema = {
            "test_files": [
                {
                    "file_name": "test_smoke_suite.py",
                    "suite_name": "Smoke Suite",
                    "description": "string",
                    "code": "python source code",
                }
            ]
        }
        return (
            "Eres un QA senior generando tests ejecutables para una aplicación web descubierta automáticamente.\n"
            "Genera código Python para pytest usando Playwright Python con API síncrona.\n"
            "Normas obligatorias:\n"
            "- Responde SOLO en JSON válido.\n"
            "- El código debe ser ejecutable directamente con pytest.\n"
            "- Usa fixtures `base_url`, `browser_page` y `credentials`.\n"
            "- No hardcodees credenciales.\n"
            "- Prioriza smoke, auth y forms si hay evidencia.\n"
            "- No generes más de 3 archivos.\n\n"
            f"Estructura esperada:\n{json.dumps(response_schema, ensure_ascii=False, indent=2)}\n\n"
            f"Datos del discovery:\n{json.dumps(relevant_payload, ensure_ascii=False, indent=2)}\n"
        )

    def _build_conftest_file(self, discovery_result, artifacts_dir: Path) -> GeneratedTestFile:
        """
        Construye el archivo auxiliar `conftest.py` con fixtures y captura de screenshots.
        """
        base_url = (discovery_result.final_url or discovery_result.url or "").rstrip("/")
        content = f'''"""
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
    return os.getenv("THEQAHUB_BASE_URL", "{base_url}")


@pytest.fixture(scope="session")
def credentials() -> dict[str, str] | None:
    """Devuelve credenciales de test desde variables de entorno si existen."""
    email = os.getenv("THEQAHUB_TEST_EMAIL")
    password = os.getenv("THEQAHUB_TEST_PASSWORD")
    if email and password:
        return {{"email": email, "password": password}}
    return None


@pytest.fixture(scope="session")
def screenshot_dir() -> Path:
    """Directorio de screenshots para fallos de ejecución."""
    target = Path(os.getenv("THEQAHUB_SCREENSHOT_DIR", "{artifacts_dir / "failure_screenshots"}"))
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
    screenshot_path = screenshot_dir / f"{{item.name}}.png"
    try:
        page.screenshot(path=str(screenshot_path), full_page=True)
    except Exception:
        pass
'''
        return GeneratedTestFile(
            file_name="conftest.py",
            relative_path="tests/conftest.py",
            suite_name="Test helpers",
            description="Fixtures compartidas y captura automática de screenshots.",
            content=content,
            test_names=[],
        )

    def _build_smoke_tests(self, discovery_result) -> str:
        """
        Construye tests básicos de smoke y navegación a partir del discovery.
        """
        title = json.dumps(discovery_result.title or "")
        internal_links = [item.get("url") for item in (discovery_result.internal_links or []) if item.get("url")]
        unique_internal = []
        seen = set()
        for url in internal_links:
            if url in seen:
                continue
            seen.add(url)
            unique_internal.append(url)
        sample_links = unique_internal[:3]

        return f'''from __future__ import annotations

from urllib.parse import urlparse


def test_homepage_carga_y_responde(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    assert browser_page.url.startswith("http")
    assert browser_page.title() is not None


def test_landing_renderiza_contenido_visible(browser_page, base_url):
    browser_page.goto(base_url, wait_until="domcontentloaded")
    body_text = browser_page.locator("body").inner_text().strip()
    assert len(body_text) > 0
'''
        + (
            f'''

def test_rutas_publicas_clave_responden(browser_page, base_url):
    host = urlparse(base_url).netloc
    for candidate in {json.dumps(sample_links)}:
        browser_page.goto(candidate, wait_until="domcontentloaded")
        assert urlparse(browser_page.url).netloc == host
'''
            if sample_links
            else ""
        )

    def _build_auth_tests(self, discovery_result, auth_routes: list[str]) -> str:
        """
        Construye tests de autenticación y protección de rutas.
        """
        login_url = (
            ((discovery_result.authenticated_discovery or {}).get("login_url"))
            or next((item.get("value") for item in ((discovery_result.structured_evidence or {}).get("auth_candidates") or []) if item.get("value")), "")
        )
        primary_route = auth_routes[0] if auth_routes else discovery_result.url
        return f'''from __future__ import annotations

import pytest


def test_ruta_protegida_redirige_o_pide_sesion(browser_page):
    browser_page.goto({json.dumps(primary_route)}, wait_until="domcontentloaded")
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
    browser_page.goto({json.dumps(login_url or primary_route)}, wait_until="domcontentloaded")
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
'''

    def _build_form_tests(self, discovery_result) -> str:
        """
        Construye tests ligeros de formulario cuando hay señales suficientes.
        """
        return '''from __future__ import annotations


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
'''

    def _write_suite_files(self, artifacts_dir: Path, files: list[GeneratedTestFile]) -> None:
        """
        Escribe en disco todos los archivos generados de la suite.
        """
        for file in files:
            target = artifacts_dir / file.relative_path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(file.content, encoding="utf-8")

    def _build_artifacts_dir(self, url: str) -> Path:
        """
        Construye el directorio donde se guardarán los tests generados.
        """
        parsed = urlparse(url if url.startswith(("http://", "https://")) else f"https://{url}")
        host = parsed.netloc or "unknown-target"
        safe_host = re.sub(r"[^a-zA-Z0-9._-]+", "_", host).strip("_")
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        return self.artifacts_root / safe_host / timestamp

    def _detect_provider(self) -> str | None:
        """
        Detecta el proveedor LLM configurado para generación de tests.
        """
        forced = (os.getenv("THEQAHUB_LLM_PROVIDER") or "").strip().lower()
        if forced in {"anthropic", "openai"}:
            return forced
        if os.getenv("ANTHROPIC_API_KEY"):
            return "anthropic"
        if os.getenv("OPENAI_API_KEY"):
            return "openai"
        return None

    def _detect_model(self, provider: str) -> str:
        """
        Devuelve el modelo a usar para la generación.
        """
        configured = (os.getenv("THEQAHUB_TESTGEN_MODEL") or os.getenv("THEQAHUB_LLM_MODEL") or "").strip()
        if configured:
            return configured
        if provider == "anthropic":
            return "claude-sonnet-4-20250514"
        return "gpt-4o"

    async def _call_provider(self, provider: str, model: str, prompt: str) -> str:
        """
        Llama al proveedor LLM configurado y devuelve el texto bruto.
        """
        if provider == "anthropic":
            return await self._call_anthropic(model, prompt)
        return await self._call_openai(model, prompt)

    async def _call_anthropic(self, model: str, prompt: str) -> str:
        """
        Llama a Anthropic para generar tests.
        """
        headers = {
            "x-api-key": os.getenv("ANTHROPIC_API_KEY", ""),
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 3200,
            "temperature": 0,
            "messages": [{"role": "user", "content": prompt}],
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        parts = data.get("content") or []
        return "\n".join(part.get("text", "") for part in parts if part.get("type") == "text").strip()

    async def _call_openai(self, model: str, prompt: str) -> str:
        """
        Llama a OpenAI para generar tests.
        """
        headers = {
            "Authorization": f"Bearer {os.getenv('OPENAI_API_KEY', '')}",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": "Responde exclusivamente con JSON válido."},
                {"role": "user", "content": prompt},
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        return (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()

    def _extract_json(self, raw_text: str) -> dict[str, Any]:
        """
        Extrae el primer objeto JSON válido de la respuesta del LLM.
        """
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 1)[-1]
            cleaned = cleaned.rsplit("```", 1)[0]
            cleaned = cleaned.replace("json", "", 1).strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("La respuesta del LLM no contiene JSON válido.")
        return json.loads(cleaned[start : end + 1])

    def _clean_code(self, code: str) -> str:
        """
        Limpia fences markdown alrededor del código generado.
        """
        cleaned = code.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 1)[-1]
            cleaned = cleaned.rsplit("```", 1)[0]
            cleaned = cleaned.replace("python", "", 1).strip()
        return cleaned

    def _extract_test_names(self, code: str) -> list[str]:
        """
        Extrae los nombres de funciones `test_*` de un archivo Python.
        """
        return re.findall(r"def\s+(test_[a-zA-Z0-9_]+)\s*\(", code)
