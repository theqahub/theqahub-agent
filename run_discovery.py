"""
Script de prueba - Fase 2: Browser Discovery Engine

Ejemplos:
    python run_discovery.py https://theqahub.es --json
    python run_discovery.py https://theqahub.es --json-pretty
    python run_discovery.py https://theqahub.es --summary
    python run_discovery.py https://theqahub.es --engine playwright --json
    python run_discovery.py https://theqahub.es --engine auto --json
    python run_discovery.py --list-engines
"""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from agent.discovery.adapters.playwright_browser_driver import PlaywrightBrowserDriver
from agent.discovery.core.browser_discovery_service import BrowserDiscoveryService
from agent.discovery.core.models import BrowserDiscoveryResult, DiscoveryOptions
from agent.discovery.engines.engine_selector import EngineSelector
from agent.discovery.postprocessing.discovery_post_processor import DiscoveryPostProcessor
from agent.discovery.renderers import JsonRenderer, PrettyJsonRenderer, SummaryRenderer
from agent.discovery.ui.engine_matrix import get_engine_matrix
from agent.reconnaissance.http_recon import recon_result_to_phase1_signals, run_recon


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="TheQAHub Agent Browser Discovery Engine")
    parser.add_argument("url", nargs="?", default="https://www.theqahub.es")
    parser.add_argument("--json", action="store_true", dest="json_output")
    parser.add_argument("--json-pretty", action="store_true")
    parser.add_argument("--summary", action="store_true")
    parser.add_argument("--output", type=str, default=None)
    parser.add_argument("--engine", default="auto", choices=["auto", "playwright", "puppeteer", "selenium", "raw_cdp"])
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--timeout-ms", type=int, default=15000)
    parser.add_argument("--screenshots", action="store_true")
    parser.add_argument("--max-pages", type=int, default=10)
    parser.add_argument("--list-engines", action="store_true")
    parser.add_argument("--recon-json", type=str, default=None)
    return parser


async def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    selector = EngineSelector()
    if args.list_engines:
        rendered = format_engines_for_terminal(selector.list_engines())
        print(rendered)
        if args.output:
            write_output(args.output, rendered)
        return

    phase1_signals = await load_phase1_signals(args.url, args.recon_json)
    resolution = selector.resolve(args.engine, phase1_signals=phase1_signals)

    options = DiscoveryOptions(
        depth=max(0, args.depth),
        timeout_ms=max(1000, args.timeout_ms),
        capture_screenshots=args.screenshots,
        max_pages=max(1, args.max_pages),
    )

    if resolution.selected_engine["id"] != "playwright":
        result = build_unimplemented_engine_result(
            url=args.url,
            requested_engine=args.engine,
            resolution=resolution.to_dict(),
        )
    else:
        driver = PlaywrightBrowserDriver(options=options)
        service = BrowserDiscoveryService(browser_driver=driver, options=options)
        result = await service.discover(
            args.url,
            discovery_context={
                "phase1_signals": phase1_signals,
                "engine_resolution": resolution.to_dict(),
                "engine_matrix": get_engine_matrix(),
            },
        )
        post_processor = DiscoveryPostProcessor()
        result = await post_processor.process(result, phase1_signals=phase1_signals)

    renderer = select_renderer(args)
    rendered = renderer.render(result)
    print(rendered)
    if args.output:
        write_output(args.output, rendered)


def select_renderer(args):
    if args.json_output:
        return JsonRenderer()
    if args.json_pretty:
        return PrettyJsonRenderer()
    return SummaryRenderer()


def write_output(output_path: str, rendered_output: str) -> None:
    Path(output_path).write_text(rendered_output, encoding="utf-8")


async def load_phase1_signals(url: str, recon_json_path: str | None) -> dict:
    """
    Carga las senales de Fase 1 desde un JSON existente o ejecuta
    reconocimiento HTTP real si no se proporciona archivo.
    """
    if not recon_json_path:
        recon_result = await run_recon(url)
        return recon_result_to_phase1_signals(recon_result)

    payload = Path(recon_json_path)
    if not payload.exists():
        raise SystemExit(f"No existe el archivo de recon JSON: {recon_json_path}")
    loaded = json.loads(payload.read_text(encoding="utf-8"))
    if loaded.get("phase") == "http_reconnaissance":
        return {
            **loaded,
            "source": "http_reconnaissance",
        }
    return loaded


def build_unimplemented_engine_result(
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
            "third_party_requests": [],
            "first_party_requests": [],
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


def format_engines_for_terminal(engines: list[dict]) -> str:
    lines = ["Motores de discovery disponibles/planned:"]
    for engine in engines:
        lines.append("")
        lines.append(f"- {engine['name']} [{engine['status']}]")
        lines.append(f"  Id: {engine['id']}")
        lines.append(f"  Descripcion: {engine['description']}")
        lines.append(f"  Best for: {', '.join(engine['best_for'])}")
        lines.append(f"  Pros: {', '.join(engine['pros'][:2])}")
        lines.append(f"  Cons: {', '.join(engine['cons'][:2])}")
    return "\n".join(lines)


if __name__ == "__main__":
    asyncio.run(main())
