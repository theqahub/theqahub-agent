"""
Analizador LLM para enriquecer el postprocesado de Browser Discovery.
"""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from typing import Any

import httpx


@dataclass
class LLMInferenceValue:
    """Representa una inferencia estructurada producida por el LLM."""

    value: str | None
    confidence: float
    evidence: list[str] = field(default_factory=list)
    type: str = "hypothesis"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMCriticalFlow:
    """Representa un flujo crítico inferido por el LLM."""

    id: str
    name: str
    description: str
    confidence: float
    steps: list[dict[str, Any]] = field(default_factory=list)
    evidence: list[str] = field(default_factory=list)
    suggested_test_types: list[str] = field(default_factory=list)
    auth_related: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMAuthArea:
    """Representa una zona que probablemente requiere autenticación."""

    url: str
    confidence: float
    reason: str
    evidence: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMRisk:
    """Representa un riesgo QA inferido por el LLM."""

    id: str
    title: str
    priority: str
    confidence: float
    description: str
    impact: str
    evidence: list[str] = field(default_factory=list)
    recommended_actions: list[str] = field(default_factory=list)
    category: str = "qa"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMRecommendedTestType:
    """Representa un tipo de testing recomendado por el LLM."""

    id: str
    name: str
    priority: str
    confidence: float
    reason: str
    scenarios: list[str] = field(default_factory=list)
    associated_risk: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMQuestionForUser:
    """Representa una pregunta que el agente necesita resolver con el usuario."""

    id: str
    question: str
    reason: str
    required_for: str
    options: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class LLMAnalysisResult:
    """Contenedor del análisis enriquecido producido por el LLM."""

    framework_detected: LLMInferenceValue
    app_type: LLMInferenceValue
    critical_flows: list[LLMCriticalFlow] = field(default_factory=list)
    auth_areas: list[LLMAuthArea] = field(default_factory=list)
    risks: list[LLMRisk] = field(default_factory=list)
    recommended_test_types: list[LLMRecommendedTestType] = field(default_factory=list)
    questions_for_user: list[LLMQuestionForUser] = field(default_factory=list)
    provider: str | None = None
    model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "framework_detected": self.framework_detected.to_dict(),
            "app_type": self.app_type.to_dict(),
            "critical_flows": [flow.to_dict() for flow in self.critical_flows],
            "auth_areas": [area.to_dict() for area in self.auth_areas],
            "risks": [risk.to_dict() for risk in self.risks],
            "recommended_test_types": [item.to_dict() for item in self.recommended_test_types],
            "questions_for_user": [question.to_dict() for question in self.questions_for_user],
            "provider": self.provider,
            "model": self.model,
        }


class LLMAnalyzer:
    """
    Analiza el resultado de browser discovery usando un LLM externo.

    El analizador intenta usar Anthropic o OpenAI en función de las variables
    de entorno disponibles. Si no hay configuración o el parseo falla,
    devuelve ``None`` para que el pipeline use las reglas fijas actuales.
    """

    def __init__(self, timeout_seconds: float = 45.0):
        self.timeout_seconds = timeout_seconds

    async def analyze(self, result, phase1_signals: dict | None = None) -> LLMAnalysisResult | None:
        """
        Ejecuta el análisis LLM y devuelve un resultado estructurado.
        """
        provider = self._detect_provider()
        if not provider:
            return None

        model = self._detect_model(provider)
        payload = self._build_prompt_payload(result, phase1_signals=phase1_signals or {})

        try:
            raw_text = await self._call_provider(provider, model, payload)
            parsed = self._extract_json(raw_text)
            analysis = self._coerce_result(parsed, provider=provider, model=model)
            return analysis
        except Exception:
            return None

    def _detect_provider(self) -> str | None:
        forced = (os.getenv("THEQAHUB_LLM_PROVIDER") or "").strip().lower()
        if forced in {"anthropic", "openai"}:
            return forced
        if os.getenv("ANTHROPIC_API_KEY"):
            return "anthropic"
        if os.getenv("OPENAI_API_KEY"):
            return "openai"
        return None

    def _detect_model(self, provider: str) -> str:
        configured = (os.getenv("THEQAHUB_LLM_MODEL") or "").strip()
        if configured:
            return configured
        if provider == "anthropic":
            return "claude-sonnet-4-20250514"
        return "gpt-4o"

    def _build_prompt_payload(self, result, phase1_signals: dict) -> str:
        browser_discovery_result_json = json.dumps(result.to_dict(), ensure_ascii=False, indent=2)
        phase1_signals_json = json.dumps(phase1_signals, ensure_ascii=False, indent=2)
        response_schema = {
            "framework_detected": {
                "value": "string|null",
                "confidence": 0.0,
                "evidence": ["string"],
                "type": "fact|hypothesis",
            },
            "app_type": {
                "value": "string|null",
                "confidence": 0.0,
                "evidence": ["string"],
                "type": "fact|hypothesis",
            },
            "critical_flows": [
                {
                    "id": "string",
                    "name": "string",
                    "description": "string",
                    "confidence": 0.0,
                    "steps": [{"label": "string", "url": "string|null"}],
                    "evidence": ["string"],
                    "suggested_test_types": ["string"],
                    "auth_related": False,
                }
            ],
            "auth_areas": [
                {
                    "url": "string",
                    "confidence": 0.0,
                    "reason": "string",
                    "evidence": ["string"],
                }
            ],
            "risks": [
                {
                    "id": "string",
                    "title": "string",
                    "priority": "P0|P1|P2",
                    "confidence": 0.0,
                    "description": "string",
                    "impact": "string",
                    "evidence": ["string"],
                    "recommended_actions": ["string"],
                    "category": "qa|auth|network|security|reliability|ux",
                }
            ],
            "recommended_test_types": [
                {
                    "id": "string",
                    "name": "string",
                    "priority": "P0|P1|P2",
                    "confidence": 0.0,
                    "reason": "string",
                    "scenarios": ["string"],
                    "associated_risk": "string|null",
                }
            ],
            "questions_for_user": [
                {
                    "id": "string",
                    "question": "string",
                    "reason": "string",
                    "required_for": "string",
                    "options": ["string"],
                }
            ],
        }
        return (
            "Eres un QA senior analizando una aplicación web que nunca has visto.\n"
            "Basándote en los datos de reconocimiento HTTP y browser discovery, infiere "
            "qué tipo de aplicación es, qué zonas son críticas y qué testing necesita.\n\n"
            "Normas obligatorias:\n"
            "- Responde SOLO en JSON válido.\n"
            "- No inventes evidencia que no esté respaldada por los datos.\n"
            "- Si algo no está claro, reduce la confianza.\n"
            "- Prioriza claridad para QA sobre exhaustividad técnica.\n"
            "- Usa ids y nombres estables en inglés para facilitar automatización.\n\n"
            f"Estructura exacta esperada:\n{json.dumps(response_schema, ensure_ascii=False, indent=2)}\n\n"
            f"Señales de Fase 1:\n{phase1_signals_json}\n\n"
            f"Datos capturados por browser discovery:\n{browser_discovery_result_json}\n"
        )

    async def _call_provider(self, provider: str, model: str, prompt: str) -> str:
        if provider == "anthropic":
            return await self._call_anthropic(model, prompt)
        return await self._call_openai(model, prompt)

    async def _call_anthropic(self, model: str, prompt: str) -> str:
        api_key = os.getenv("ANTHROPIC_API_KEY")
        headers = {
            "x-api-key": api_key or "",
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 2400,
            "temperature": 0,
            "messages": [{"role": "user", "content": prompt}],
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post("https://api.anthropic.com/v1/messages", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        parts = data.get("content") or []
        text_chunks = [part.get("text", "") for part in parts if part.get("type") == "text"]
        return "\n".join(text_chunks).strip()

    async def _call_openai(self, model: str, prompt: str) -> str:
        api_key = os.getenv("OPENAI_API_KEY")
        headers = {
            "Authorization": f"Bearer {api_key}",
            "content-type": "application/json",
        }
        payload = {
            "model": model,
            "temperature": 0,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": "Eres un QA senior. Responde exclusivamente en JSON válido.",
                },
                {
                    "role": "user",
                    "content": prompt,
                },
            ],
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=payload)
            response.raise_for_status()
            data = response.json()
        return (((data.get("choices") or [{}])[0].get("message") or {}).get("content") or "").strip()

    def _extract_json(self, raw_text: str) -> dict[str, Any]:
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("```", 1)[-1]
            cleaned = cleaned.rsplit("```", 1)[0]
            cleaned = cleaned.replace("json", "", 1).strip()
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end == -1:
            raise ValueError("No se pudo localizar un objeto JSON en la respuesta del LLM.")
        return json.loads(cleaned[start : end + 1])

    def _coerce_result(self, payload: dict[str, Any], provider: str, model: str) -> LLMAnalysisResult:
        framework = self._coerce_inference(payload.get("framework_detected"))
        app_type = self._coerce_inference(payload.get("app_type"))
        critical_flows = [self._coerce_flow(item, index) for index, item in enumerate(payload.get("critical_flows") or [])]
        auth_areas = [self._coerce_auth_area(item) for item in (payload.get("auth_areas") or []) if item]
        risks = [self._coerce_risk(item, index) for index, item in enumerate(payload.get("risks") or [])]
        recommended_test_types = [
            self._coerce_test_type(item, index)
            for index, item in enumerate(payload.get("recommended_test_types") or [])
        ]
        questions = [self._coerce_question(item, index) for index, item in enumerate(payload.get("questions_for_user") or [])]
        return LLMAnalysisResult(
            framework_detected=framework,
            app_type=app_type,
            critical_flows=critical_flows,
            auth_areas=auth_areas,
            risks=risks,
            recommended_test_types=recommended_test_types,
            questions_for_user=questions,
            provider=provider,
            model=model,
        )

    def _coerce_inference(self, value: Any) -> LLMInferenceValue:
        value = value or {}
        return LLMInferenceValue(
            value=value.get("value"),
            confidence=self._to_confidence(value.get("confidence")),
            evidence=self._as_string_list(value.get("evidence")),
            type=value.get("type") or "hypothesis",
        )

    def _coerce_flow(self, value: dict[str, Any], index: int) -> LLMCriticalFlow:
        return LLMCriticalFlow(
            id=value.get("id") or f"llm_flow_{index + 1}",
            name=value.get("name") or f"LLM Flow {index + 1}",
            description=value.get("description") or "Critical flow inferred by the LLM.",
            confidence=self._to_confidence(value.get("confidence")),
            steps=value.get("steps") or [],
            evidence=self._as_string_list(value.get("evidence")),
            suggested_test_types=self._as_string_list(value.get("suggested_test_types")),
            auth_related=bool(value.get("auth_related")),
        )

    def _coerce_auth_area(self, value: dict[str, Any]) -> LLMAuthArea:
        return LLMAuthArea(
            url=value.get("url") or "",
            confidence=self._to_confidence(value.get("confidence")),
            reason=value.get("reason") or "",
            evidence=self._as_string_list(value.get("evidence")),
        )

    def _coerce_risk(self, value: dict[str, Any], index: int) -> LLMRisk:
        return LLMRisk(
            id=value.get("id") or f"llm_risk_{index + 1}",
            title=value.get("title") or f"LLM risk {index + 1}",
            priority=(value.get("priority") or "P2").upper(),
            confidence=self._to_confidence(value.get("confidence")),
            description=value.get("description") or "",
            impact=value.get("impact") or "",
            evidence=self._as_string_list(value.get("evidence")),
            recommended_actions=self._as_string_list(value.get("recommended_actions")),
            category=value.get("category") or "qa",
        )

    def _coerce_test_type(self, value: dict[str, Any], index: int) -> LLMRecommendedTestType:
        return LLMRecommendedTestType(
            id=value.get("id") or f"llm_test_type_{index + 1}",
            name=value.get("name") or f"Recommended testing {index + 1}",
            priority=(value.get("priority") or "P2").upper(),
            confidence=self._to_confidence(value.get("confidence")),
            reason=value.get("reason") or "",
            scenarios=self._as_string_list(value.get("scenarios")),
            associated_risk=value.get("associated_risk"),
        )

    def _coerce_question(self, value: dict[str, Any], index: int) -> LLMQuestionForUser:
        return LLMQuestionForUser(
            id=value.get("id") or f"llm_question_{index + 1}",
            question=value.get("question") or "",
            reason=value.get("reason") or "",
            required_for=value.get("required_for") or "unknown",
            options=self._as_string_list(value.get("options")),
        )

    def _as_string_list(self, value: Any) -> list[str]:
        if not isinstance(value, list):
            return []
        return [str(item) for item in value if item is not None][:8]

    def _to_confidence(self, value: Any) -> float:
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            return 0.0
        return round(min(max(numeric, 0.0), 1.0), 2)
