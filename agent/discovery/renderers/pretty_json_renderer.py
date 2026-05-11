"""
Pretty JSON renderer.
"""

from __future__ import annotations

import json

from agent.discovery.renderers.base_renderer import DiscoveryRenderer


class PrettyJsonRenderer(DiscoveryRenderer):
    def render(self, result) -> str:
        return json.dumps(result.to_dict(), indent=2, ensure_ascii=False)

