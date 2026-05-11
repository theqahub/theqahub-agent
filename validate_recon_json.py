"""
Validacion minima de serializacion JSON para la Fase 1.

Uso:
    python3 validate_recon_json.py
"""

import json

from agent.reconnaissance.http_recon import ReconResult


def main() -> None:
    result = ReconResult(
        url="https://example.com",
        reachable=True,
        final_url="https://example.com/",
        status_code=200,
        response_time_ms=123,
        rendering_type="unknown",
        rendering_confidence=0.0,
    )
    payload = result.to_dict()
    json.dumps(payload, ensure_ascii=False)
    print("JSON serializable: OK")


if __name__ == "__main__":
    main()
