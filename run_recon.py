"""
Script de prueba — Fase 1: Reconocimiento HTTP pasivo
Uso: python run_recon.py <url>
"""

import asyncio
import json
import sys
from agent.reconnaissance.http_recon import run_recon, format_result


async def main():
    args = sys.argv[1:]
    json_output = "--json" in args
    positional_args = [arg for arg in args if arg != "--json"]
    url = positional_args[0] if positional_args else "https://www.theqahub.es"

    if not json_output:
        print(f"\nIniciando reconocimiento de: {url}\n")
        print("─" * 55)

    result = await run_recon(url)

    if json_output:
        print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    else:
        print(format_result(result))
        print("─" * 55)


if __name__ == "__main__":
    asyncio.run(main())
