"""
Runner asíncrono para ejecutar suites de tests generadas por TheQAHub Agent.
"""

from __future__ import annotations

import asyncio
import os
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from agent.testing.models import GeneratedTestSuite, TestFailure, TestRunResult


class TestRunner:
    """Ejecuta suites generadas con pytest y estructura el resultado."""

    async def run(
        self,
        generated_suite: GeneratedTestSuite,
        credentials: dict[str, str] | None = None,
    ) -> TestRunResult:
        """
        Ejecuta una suite generada y devuelve un resultado estructurado.
        """
        tests_dir = Path(generated_suite.artifacts_dir) / "tests"
        junit_xml_path = Path(generated_suite.artifacts_dir) / "pytest-report.xml"
        screenshot_dir = Path(generated_suite.artifacts_dir) / "failure_screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)

        if not tests_dir.exists():
            return TestRunResult(
                executed=False,
                success=False,
                command=[],
                return_code=None,
                stdout="",
                stderr="No existe el directorio de tests generado.",
                duration_seconds=0.0,
                artifacts_dir=generated_suite.artifacts_dir,
                junit_xml_path=str(junit_xml_path),
            )

        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            str(tests_dir),
            f"--junitxml={junit_xml_path}",
        ]

        env = os.environ.copy()
        env["THEQAHUB_BASE_URL"] = generated_suite.base_url
        env["THEQAHUB_SCREENSHOT_DIR"] = str(screenshot_dir)
        if credentials:
            if credentials.get("email"):
                env["THEQAHUB_TEST_EMAIL"] = credentials["email"]
            if credentials.get("password"):
                env["THEQAHUB_TEST_PASSWORD"] = credentials["password"]

        start = time.monotonic()
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout_bytes, stderr_bytes = await process.communicate()
        except FileNotFoundError as exc:
            return TestRunResult(
                executed=False,
                success=False,
                command=command,
                return_code=None,
                stdout="",
                stderr=str(exc),
                duration_seconds=round(time.monotonic() - start, 3),
                artifacts_dir=generated_suite.artifacts_dir,
                junit_xml_path=str(junit_xml_path),
            )

        duration = round(time.monotonic() - start, 3)
        stdout = stdout_bytes.decode("utf-8", errors="replace")
        stderr = stderr_bytes.decode("utf-8", errors="replace")
        summary = self._parse_junit_xml(junit_xml_path, screenshot_dir)

        return TestRunResult(
            executed=True,
            success=process.returncode == 0,
            command=command,
            return_code=process.returncode,
            stdout=stdout,
            stderr=stderr,
            duration_seconds=duration,
            passed_tests=summary["passed_tests"],
            failed_tests=summary["failed_tests"],
            skipped_tests=summary["skipped_tests"],
            total_tests=summary["total_tests"],
            failures=summary["failures"],
            artifacts_dir=generated_suite.artifacts_dir,
            junit_xml_path=str(junit_xml_path),
        )

    def _parse_junit_xml(self, junit_xml_path: Path, screenshot_dir: Path) -> dict:
        """
        Parsea el XML JUnit de pytest y devuelve un resumen estructurado.
        """
        empty = {
            "passed_tests": 0,
            "failed_tests": 0,
            "skipped_tests": 0,
            "total_tests": 0,
            "failures": [],
        }
        if not junit_xml_path.exists():
            return empty

        try:
            tree = ET.parse(junit_xml_path)
        except ET.ParseError:
            return empty

        root = tree.getroot()
        suites = [root] if root.tag == "testsuite" else root.findall("testsuite")
        failures: list[TestFailure] = []
        total = 0
        failed = 0
        skipped = 0

        for suite in suites:
            for case in suite.findall("testcase"):
                total += 1
                test_name = case.attrib.get("name", "unknown_test")
                file_path = case.attrib.get("file", "")
                failure_node = case.find("failure")
                error_node = case.find("error")
                skipped_node = case.find("skipped")
                if skipped_node is not None:
                    skipped += 1
                if failure_node is not None or error_node is not None:
                    failed += 1
                    node = failure_node if failure_node is not None else error_node
                    screenshot_path = screenshot_dir / f"{test_name}.png"
                    failures.append(
                        TestFailure(
                            test_name=test_name,
                            file_path=file_path,
                            message=(node.attrib.get("message", "") if node is not None else ""),
                            traceback=(node.text or "" if node is not None else ""),
                            screenshot_path=str(screenshot_path) if screenshot_path.exists() else None,
                        )
                    )

        passed = max(total - failed - skipped, 0)
        return {
            "passed_tests": passed,
            "failed_tests": failed,
            "skipped_tests": skipped,
            "total_tests": total,
            "failures": failures,
        }
