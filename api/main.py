from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from agent.discovery.adapters.playwright_browser_driver import PlaywrightBrowserDriver
from agent.discovery.core.browser_discovery_service import BrowserDiscoveryService
from agent.discovery.core.models import BrowserDiscoveryResult, DiscoveryOptions
from agent.discovery.engines.engine_selector import EngineSelector
from agent.discovery.postprocessing.discovery_post_processor import DiscoveryPostProcessor
from agent.discovery.ui.engine_matrix import get_engine_matrix
from agent.reconnaissance.http_recon import recon_result_to_phase1_signals, run_recon
from agent.testing.models import TestRunResult
from agent.testing.test_generator import TestGenerator
from agent.testing.test_runner import TestRunner
from api.schemas import DiscoverRequest, HealthResponse


app = FastAPI(title="TheQAHub Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@app.post("/discover")
async def discover(payload: DiscoverRequest) -> dict:
    recon_result = await run_recon(str(payload.url))
    phase1_signals = recon_result_to_phase1_signals(recon_result)

    selector = EngineSelector()
    resolution = selector.resolve(payload.engine, phase1_signals=phase1_signals)

    options = DiscoveryOptions()
    if resolution.selected_engine["id"] != "playwright":
        result = _build_unimplemented_engine_result(
            url=str(payload.url),
            requested_engine=payload.engine,
            resolution=resolution.to_dict(),
        )
        return result.to_dict()

    try:
        driver = PlaywrightBrowserDriver(options=options)
        service = BrowserDiscoveryService(browser_driver=driver, options=options)
        result = await service.discover(
            str(payload.url),
            discovery_context={
                "phase1_signals": phase1_signals,
                "engine_resolution": resolution.to_dict(),
                "engine_matrix": get_engine_matrix(),
                "credentials": payload.credentials.model_dump() if payload.credentials else None,
            },
        )
        result = await DiscoveryPostProcessor().process(result, phase1_signals=phase1_signals)
        if payload.run_tests:
            credentials = payload.credentials.model_dump() if payload.credentials else None
            try:
                generated_suite = await TestGenerator().generate(result, credentials=credentials)
                result.generated_tests = generated_suite
                result.test_run = await TestRunner().run(generated_suite, credentials=credentials)
            except Exception as exc:
                metadata = result.metadata or {}
                metadata["test_pipeline_error"] = {
                    "message": "La fase de generación o ejecución de tests falló.",
                    "raw_error": str(exc),
                }
                result.metadata = metadata
                result.test_run = TestRunResult(
                    executed=False,
                    success=False,
                    command=[],
                    return_code=None,
                    stdout="",
                    stderr=str(exc),
                    duration_seconds=0.0,
                    passed_tests=0,
                    failed_tests=0,
                    skipped_tests=0,
                    total_tests=0,
                    failures=[],
                    artifacts_dir=result.generated_tests.artifacts_dir if result.generated_tests else None,
                    junit_xml_path=None,
                )
        return result.to_dict()
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail={
                "type": "api_runtime_error",
                "message": "Browser discovery failed unexpectedly.",
                "raw_error": str(exc),
            },
        ) from exc


def _build_unimplemented_engine_result(
    url: str,
    requested_engine: str,
    resolution: dict,
) -> BrowserDiscoveryResult:
    selected_engine = resolution["selected_engine"]
    return BrowserDiscoveryResult(
        url=url,
        engine_used=selected_engine["id"],
        reachable=False,
        error=(
            f"El engine solicitado/resuelto es '{selected_engine['id']}', pero aun no esta implementado en este repositorio. "
            "Playwright es el unico driver disponible hoy."
        ),
        metadata={
            "engine_resolution": resolution,
            "requested_engine": requested_engine,
        },
        target={
            "url": url,
            "final_url": None,
            "title": None,
            "reachable": False,
        },
        runtime_discovery={
            "rendering_signals": [],
            "internal_links": [],
            "external_links": [],
            "clickables": [],
            "forms": [],
            "inputs": [],
            "storage": {"localStorage": [], "sessionStorage": []},
            "cookies": [],
            "redirects": [],
        },
        network_capture={
            "requests": [],
            "xhr_fetch_requests": [],
            "failed_requests": [],
            "failed_requests_grouped": [],
            "third_party_requests": [],
            "first_party_requests": [],
            "third_party_summary": [],
            "first_party_summary": [],
            "third_party_domains": [],
            "first_party_domains": [],
        },
        runtime_errors={
            "console_errors": [],
            "page_errors": [],
            "browser_runtime_error": None,
        },
        structured_evidence={
            "internal_links": [],
            "external_links": [],
            "clickables": [],
            "forms": [],
            "inputs": [],
            "storage_keys": [],
            "network_failures": [],
            "api_candidates": [],
            "auth_candidates": [],
        },
        inferences={
            "application_type": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
            "frontend_framework": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
            "auth_model": {"value": None, "confidence": 0.0, "evidence": [], "type": "hypothesis"},
            "risk_hypotheses": [],
        },
        recommendations={
            "engine_resolution": resolution,
            "engine_matrix": get_engine_matrix(),
            "next_questions": [],
        },
        navigation_flows=[],
    )
