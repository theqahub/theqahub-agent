"""
Compact JSON renderer.
"""

from __future__ import annotations

import json

from agent.discovery.renderers.base_renderer import DiscoveryRenderer


class JsonRenderer(DiscoveryRenderer):
    def render(self, result) -> str:
        return json.dumps(result.to_dict(), ensure_ascii=False, separators=(",", ":"))

