"""
Context-aware engine selection for browser discovery.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from agent.discovery.engines.engine_registry import get_registered_engine, list_registered_engines


@dataclass
class EngineResolution:
    requested_engine: str
    selected_engine: dict[str, Any]
    recommended_engine: dict[str, Any]
    alternative_engines: list[dict[str, Any]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    fallback_used: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "requested_engine": self.requested_engine,
            "selected_engine": self.selected_engine,
            "recommended_engine": self.recommended_engine,
            "alternative_engines": self.alternative_engines,
            "reasons": self.reasons,
            "fallback_used": self.fallback_used,
        }


class EngineSelector:
    def list_engines(self) -> list[dict[str, Any]]:
        return list_registered_engines()

    def get_engine(self, engine_id: str) -> dict[str, Any] | None:
        return get_registered_engine(engine_id)

    def resolve(self, engine_id: str, phase1_signals: Optional[dict[str, Any]] = None) -> EngineResolution:
        phase1_signals = phase1_signals or {}

        if engine_id != "auto":
            engine = self.get_engine(engine_id)
            if not engine:
                raise ValueError(f"Engine no reconocido: {engine_id}")
            return EngineResolution(
                requested_engine=engine_id,
                selected_engine=engine,
                recommended_engine=engine,
                alternative_engines=[
                    candidate
                    for candidate in self._build_ranked_candidates(phase1_signals)
                    if candidate["id"] != engine_id
                ][:3],
                reasons=[f"El usuario forzo el engine '{engine_id}'."],
                fallback_used=False,
            )

        ranked_candidates = self._build_ranked_candidates(phase1_signals)
        recommended = ranked_candidates[0]
        selected = next((engine for engine in ranked_candidates if engine["status"] == "available"), recommended)
        fallback_used = selected["id"] != recommended["id"]

        reasons = self._explain_auto_resolution(phase1_signals, recommended, selected, fallback_used)
        return EngineResolution(
            requested_engine="auto",
            selected_engine=selected,
            recommended_engine=recommended,
            alternative_engines=ranked_candidates[1:4],
            reasons=reasons,
            fallback_used=fallback_used,
        )

    def _build_ranked_candidates(self, phase1_signals: dict[str, Any]) -> list[dict[str, Any]]:
        engines = [engine for engine in self.list_engines() if engine["id"] != "auto"]
        scored = [(self._score_engine(engine, phase1_signals), engine) for engine in engines]
        scored.sort(key=lambda item: item[0], reverse=True)
        return [engine for _, engine in scored]

    def _score_engine(self, engine: dict[str, Any], phase1_signals: dict[str, Any]) -> int:
        score = 0
        rendering_type = phase1_signals.get("rendering", {}).get("type")
        frontend = phase1_signals.get("frontend", {}).get("framework")
        security = phase1_signals.get("security", {})
        metadata = phase1_signals.get("metadata", {})

        wants_cross_browser = bool(metadata.get("needs_cross_browser"))
        enterprise_legacy = bool(metadata.get("enterprise_legacy"))
        chromium_only = bool(metadata.get("chromium_only"))
        wants_low_level = bool(metadata.get("needs_low_level_runtime_control"))
        ci_modern = bool(metadata.get("modern_ci"))

        if rendering_type == "spa":
            if engine["id"] in {"playwright", "puppeteer"}:
                score += 4
            if engine["id"] == "raw_cdp":
                score += 2
        if rendering_type == "ssr":
            if engine["id"] in {"playwright", "selenium"}:
                score += 3
        if rendering_type == "static":
            if engine["id"] in {"selenium", "playwright"}:
                score += 1

        if frontend in {"React", "Next.js", "Vue", "Angular", "Create React App"}:
            if engine["id"] in {"playwright", "puppeteer"}:
                score += 3

        if wants_cross_browser:
            if engine["id"] in {"playwright", "selenium"}:
                score += 4
            if engine["id"] == "puppeteer":
                score -= 1

        if enterprise_legacy:
            if engine["id"] == "selenium":
                score += 5
            if engine["id"] == "raw_cdp":
                score -= 2

        if chromium_only:
            if engine["id"] in {"puppeteer", "raw_cdp"}:
                score += 4
            if engine["id"] == "playwright":
                score += 2

        if wants_low_level:
            if engine["id"] == "raw_cdp":
                score += 5
            if engine["id"] == "puppeteer":
                score += 3

        if ci_modern:
            if engine["id"] in {"playwright", "puppeteer"}:
                score += 3

        if security.get("headers", {}).get("CSP") is False:
            if engine["id"] in {"playwright", "puppeteer", "raw_cdp"}:
                score += 1

        if engine["status"] == "available":
            score += 1

        return score

    def _explain_auto_resolution(
        self,
        phase1_signals: dict[str, Any],
        recommended: dict[str, Any],
        selected: dict[str, Any],
        fallback_used: bool,
    ) -> list[str]:
        reasons: list[str] = []
        rendering_type = phase1_signals.get("rendering", {}).get("type")
        frontend = phase1_signals.get("frontend", {}).get("framework")
        metadata = phase1_signals.get("metadata", {})

        if rendering_type == "spa":
            reasons.append("La app parece una SPA o app con fuerte dependencia de runtime JS.")
        elif rendering_type == "ssr":
            reasons.append("La app muestra senales de contenido prerenderizado con navegacion browser relevante.")
        elif rendering_type == "static":
            reasons.append("La app parece menos dinamica, asi que el selector pondera amplitud y compatibilidad.")

        if frontend:
            reasons.append(f"Framework detectado en Fase 1: {frontend}.")
        if metadata.get("needs_cross_browser"):
            reasons.append("El contexto prioriza compatibilidad cross-browser.")
        if metadata.get("enterprise_legacy"):
            reasons.append("El contexto operativo sugiere un paisaje enterprise/legacy.")
        if metadata.get("needs_low_level_runtime_control"):
            reasons.append("Se busca observabilidad o control tecnico de bajo nivel.")

        reasons.append(f"Recomendacion tecnica principal: {recommended['name']}.")
        if fallback_used:
            reasons.append(
                f"{recommended['name']} aun no esta implementado en este repositorio; se ejecuta {selected['name']} como mejor opcion disponible."
            )
        else:
            reasons.append(f"El engine seleccionado para ejecutar discovery es {selected['name']}.")
        return reasons
