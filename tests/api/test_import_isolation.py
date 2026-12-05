"""Verify the core package does not import optional API dependencies."""

from __future__ import annotations

import subprocess
import sys


_BLOCK_OPTIONAL_DEPENDENCIES = r"""
import importlib.abc
import sys

class BlockOptionalDependencies(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if (
            fullname == "fastapi"
            or fullname.startswith("fastapi.")
            or fullname == "starlette"
            or fullname.startswith("starlette.")
        ):
            raise ModuleNotFoundError(
                "optional API dependency intentionally blocked",
                name=fullname.split(".")[0],
            )
        return None

sys.meta_path.insert(0, BlockOptionalDependencies())
"""


def _run_without_api_dependencies(statement: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", f"{_BLOCK_OPTIONAL_DEPENDENCIES}\n{statement}"],
        capture_output=True,
        text=True,
        check=False,
    )


def test_core_import_without_fastapi() -> None:
    result = _run_without_api_dependencies(
        "import bondforge; print(bondforge.__version__)"
    )
    assert result.returncode == 0, result.stderr
    assert "0.1.0" in result.stdout


def test_core_modules_import_without_fastapi() -> None:
    result = _run_without_api_dependencies(
        "from bondforge import instruments, pricing, analytics, schedule, "
        "day_count, calendars, currencies, enums, exceptions, config; print('OK')"
    )
    assert result.returncode == 0, result.stderr
    assert "OK" in result.stdout


def test_api_import_fails_when_fastapi_is_unavailable() -> None:
    result = _run_without_api_dependencies(
        "from bondforge.api.app import create_app"
    )
    assert result.returncode != 0
    assert "optional API dependency intentionally blocked" in result.stderr
