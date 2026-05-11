"""
Modelos tipados para la generación y ejecución de tests.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class GeneratedTestFile:
    """Representa un archivo de tests generado por el agente."""

    file_name: str
    relative_path: str
    suite_name: str
    description: str
    content: str
    test_names: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        """Serializa el archivo generado a un diccionario."""
        return asdict(self)


@dataclass
class GeneratedTestSuite:
    """Representa un conjunto de tests listos para ejecutar con pytest."""

    framework: str
    language: str
    base_url: str
    artifacts_dir: str
    suggested_command: str
    generation_mode: str
    files: list[GeneratedTestFile] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    provider: str | None = None
    model: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serializa la suite generada a un diccionario."""
        payload = asdict(self)
        payload["files"] = [item.to_dict() for item in self.files]
        return payload


@dataclass
class TestFailure:
    """Representa el detalle estructurado de un test fallido."""

    test_name: str
    file_path: str
    message: str
    traceback: str
    screenshot_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serializa el fallo de test a un diccionario."""
        return asdict(self)


@dataclass
class TestRunResult:
    """Resultado estructurado de la ejecución de una suite de tests."""

    executed: bool
    success: bool
    command: list[str] = field(default_factory=list)
    return_code: int | None = None
    stdout: str = ""
    stderr: str = ""
    duration_seconds: float = 0.0
    passed_tests: int = 0
    failed_tests: int = 0
    skipped_tests: int = 0
    total_tests: int = 0
    failures: list[TestFailure] = field(default_factory=list)
    artifacts_dir: str | None = None
    junit_xml_path: str | None = None

    def to_dict(self) -> dict[str, Any]:
        """Serializa el resultado de ejecución a un diccionario."""
        payload = asdict(self)
        payload["failures"] = [item.to_dict() for item in self.failures]
        return payload
