"""
Build post-processed recommendations for browser discovery.
"""

from __future__ import annotations


class RecommendationsBuilder:
    def build(self, result) -> dict:
        recommendations = result.recommendations or {}
        engine_resolution = recommendations.get("engine_resolution", {})
        engine_matrix = recommendations.get("engine_matrix", [])
        next_questions = []
        llm_analysis = ((result.metadata or {}).get("llm_analysis") or {})
        llm_recommended_test_types = llm_analysis.get("recommended_test_types") or []
        llm_questions = llm_analysis.get("questions_for_user") or []

        auth_candidates = (result.structured_evidence or {}).get("auth_candidates", [])
        forms = result.forms or []
        api_candidates = (result.structured_evidence or {}).get("api_candidates", [])

        if auth_candidates:
            next_questions.append({
                "id": "auth-credentials-for-private-area",
                "question": "Se detectó una ruta candidata autenticada. ¿Quieres aportar credenciales de test para explorar zona privada?",
                "reason": "El discovery anónimo sugiere áreas autenticadas no recorridas todavía.",
                "required_for": "authenticated-discovery",
                "options": ["aportar credenciales", "seguir en anónimo", "posponer"],
            })
        if forms:
            next_questions.append({
                "id": "safe-form-analysis",
                "question": "Se detectaron formularios públicos. ¿Quieres permitir una fase safe-form-analysis sin enviar datos?",
                "reason": "Podemos perfilar estructura y validaciones visibles sin modificar estado.",
                "required_for": "form-discovery",
                "options": ["sí", "no", "más tarde"],
            })
        if api_candidates:
            next_questions.append({
                "id": "api-contract-discovery",
                "question": "Se detectaron endpoints API. ¿Quieres activar API contract discovery en la siguiente fase?",
                "reason": "La app ya muestra llamadas que pueden enriquecer la comprensión funcional y técnica.",
                "required_for": "api-discovery",
                "options": ["sí", "no", "depende del alcance"],
            })

        for question in llm_questions:
            if not any(existing.get("id") == question.get("id") for existing in next_questions):
                next_questions.append(question)

        return {
            "engine_resolution": engine_resolution,
            "engine_matrix": engine_matrix,
            "next_questions": next_questions,
            "recommended_test_types": llm_recommended_test_types,
        }
