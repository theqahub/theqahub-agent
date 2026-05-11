"""
Base renderer contract for Browser Discovery output.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class DiscoveryRenderer(ABC):
    @abstractmethod
    def render(self, result) -> str:
        pass

