"""
Engine registry for Browser Discovery Engine.
"""

from __future__ import annotations


ENGINE_REGISTRY = {
    "auto": {
        "id": "auto",
        "name": "Auto Selector",
        "status": "available",
        "description": "Resuelve el motor mas adecuado segun senales tecnicas, contexto operativo y disponibilidad real.",
        "best_for": ["orquestacion contextual", "pipelines multi-entorno", "agentes que adaptan estrategia"],
        "not_recommended_for": ["auditorias donde el motor debe fijarse manualmente", "benchmarks estrictos entre motores"],
        "technical_factors": {
            "strategy": "selection-layer",
            "runtime_dependency": "delegates-to-concrete-engine",
        },
        "pros": [
            "Evita sesgos hacia un solo framework",
            "Permite evolucionar el producto sin reescribir el core",
        ],
        "cons": [
            "Necesita buenas senales de entrada para decidir mejor",
            "Su calidad depende de la madurez del registry y del selector",
        ],
        "decision_criteria": [
            "tipo de app",
            "entorno enterprise o cloud",
            "necesidad de cross-browser",
            "nivel de observabilidad",
        ],
        "required_runtime": ["selector logic only"],
        "supported_browsers": ["depends on selected engine"],
        "supported_languages": ["python control layer"],
        "cloud_ci_fit": "Muy bueno si existe al menos un driver instalable en CI",
        "enterprise_fit": "Muy bueno cuando se necesita gobernanza y criterio explicable",
        "maintenance_cost": "Moderado",
        "complexity_level": "Intermedia",
    },
    "playwright": {
        "id": "playwright",
        "name": "Playwright",
        "status": "available",
        "description": "Motor moderno y estable para exploracion browser con buena cobertura de runtime, red y storage.",
        "best_for": ["SPA React/Vue/Angular", "CI/CD moderno", "discovery con mucha actividad JS", "microfrontends modernos"],
        "not_recommended_for": ["entornos que dependen de stacks Selenium heredados", "equipos atados a tooling Java-only legacy"],
        "technical_factors": {
            "js_runtime_visibility": "strong",
            "cross_browser_model": "single-api multi-browser",
            "network_observability": "strong",
        },
        "pros": [
            "Excelente estabilidad en apps renderizadas por JS",
            "Modelo consistente para Chromium, Firefox y WebKit",
            "Muy buena captura de consola, red y storage",
        ],
        "cons": [
            "Introduce runtime y browsers propios a gestionar",
            "No siempre encaja con organizaciones estandarizadas en Selenium",
        ],
        "decision_criteria": [
            "SPAs modernas",
            "necesidad de observabilidad profunda",
            "equipos de plataforma modernos",
        ],
        "required_runtime": ["playwright python package", "browser binaries"],
        "supported_browsers": ["Chromium", "Firefox", "WebKit"],
        "supported_languages": ["Python", "TypeScript", "Java", "C#", "Go"],
        "cloud_ci_fit": "Muy bueno en pipelines modernos con containers o runners efimeros",
        "enterprise_fit": "Bueno, especialmente en equipos que ya aceptan toolchains modernos",
        "maintenance_cost": "Moderado",
        "complexity_level": "Intermedia",
    },
    "puppeteer": {
        "id": "puppeteer",
        "name": "Puppeteer",
        "status": "planned",
        "description": "Motor centrado en Chromium con gran control sobre apps JS y buena integracion con observabilidad de bajo nivel.",
        "best_for": ["SPAs Chromium-first", "instrumentacion profunda en Chrome", "observabilidad runtime"],
        "not_recommended_for": ["estrategias multi-browser fuertes", "organizaciones que necesitan IE/legacy tooling"],
        "technical_factors": {
            "js_runtime_visibility": "strong",
            "cross_browser_model": "limited",
            "cdp_control": "strong",
        },
        "pros": [
            "Control muy fino sobre Chromium/CDP",
            "Buen encaje para apps modernas intensivas en JS",
        ],
        "cons": [
            "Menor neutralidad multi-browser",
            "Menor valor si la empresa exige browser parity amplia",
        ],
        "decision_criteria": [
            "observabilidad profunda en Chromium",
            "plataformas Chrome-centric",
            "necesidad de CDP detallado",
        ],
        "required_runtime": ["node or compatible runtime", "browser binaries"],
        "supported_browsers": ["Chromium", "Chrome"],
        "supported_languages": ["JavaScript", "TypeScript", "community bindings"],
        "cloud_ci_fit": "Muy bueno en entornos Chromium-first",
        "enterprise_fit": "Bueno si la estandarizacion browser no exige mucha amplitud",
        "maintenance_cost": "Moderado",
        "complexity_level": "Intermedia",
    },
    "selenium": {
        "id": "selenium",
        "name": "Selenium",
        "status": "planned",
        "description": "Motor clasico con gran alcance enterprise y compatibilidad amplia, especialmente util en paisajes legacy y cross-browser.",
        "best_for": ["enterprise tradicional", "apps legacy", "necesidad fuerte de cross-browser", "gobierno corporativo"],
        "not_recommended_for": ["prototipos ligeros que buscan observabilidad profunda sin overhead", "equipos que priorizan DX moderna"],
        "technical_factors": {
            "legacy_fit": "strong",
            "cross_browser_model": "strong",
            "runtime_observability": "moderate",
        },
        "pros": [
            "Amplia adopcion corporativa",
            "Compatibilidad extensa con browsers y grids",
            "Muy buen encaje en paisajes de automatizacion tradicionales",
        ],
        "cons": [
            "Mayor friccion operativa que motores mas modernos",
            "La captura de observabilidad puede requerir mas piezas auxiliares",
        ],
        "decision_criteria": [
            "gobierno enterprise",
            "necesidad de compatibilidad amplia",
            "ecosistemas legacy",
        ],
        "required_runtime": ["selenium bindings", "browser drivers or grid"],
        "supported_browsers": ["Chrome", "Firefox", "Edge", "Safari", "remote grids"],
        "supported_languages": ["Java", "Python", "C#", "JavaScript", "Ruby", "Kotlin"],
        "cloud_ci_fit": "Bueno si ya existe grid o servicio gestionado",
        "enterprise_fit": "Excelente en organizaciones tradicionales",
        "maintenance_cost": "Alto-moderado",
        "complexity_level": "Media-alta",
    },
    "raw_cdp": {
        "id": "raw_cdp",
        "name": "Raw CDP",
        "status": "planned",
        "description": "Capa de control de muy bajo nivel sobre Chrome DevTools Protocol para casos que piden maxima instrumentacion y control tecnico.",
        "best_for": ["instrumentacion avanzada", "observabilidad profunda", "analisis runtime especializado"],
        "not_recommended_for": ["equipos que necesitan velocidad de adopcion", "landscapes multi-browser", "operacion simple"],
        "technical_factors": {
            "low_level_control": "very-strong",
            "browser_scope": "chromium-only",
            "maintenance_profile": "high",
        },
        "pros": [
            "Maximo control tecnico sobre eventos del browser",
            "Permite modelos de exploracion muy customizados",
        ],
        "cons": [
            "Coste alto de mantenimiento",
            "Mayor complejidad y menor portabilidad",
        ],
        "decision_criteria": [
            "telemetria avanzada",
            "casos de producto muy especializados",
            "necesidad de control CDP puro",
        ],
        "required_runtime": ["cdp client", "chromium-compatible browser"],
        "supported_browsers": ["Chromium", "Chrome", "Edge Chromium"],
        "supported_languages": ["varios, segun cliente CDP"],
        "cloud_ci_fit": "Bueno si el equipo acepta mayor complejidad operativa",
        "enterprise_fit": "Selectivo, mas comun en plataformas expertas que en equipos generalistas",
        "maintenance_cost": "Alto",
        "complexity_level": "Alta",
    },
}


def list_registered_engines() -> list[dict]:
    return [ENGINE_REGISTRY[key] for key in ["auto", "playwright", "puppeteer", "selenium", "raw_cdp"]]


def get_registered_engine(engine_id: str) -> dict | None:
    return ENGINE_REGISTRY.get(engine_id)

