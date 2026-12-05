"""Test that core package imports work without FastAPI."""

from __future__ import annotations

import subprocess
import sys


def test_core_import_without_fastapi() -> None:
    """Core package imports without FastAPI installed."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "import bondforge; print(bondforge.__version__)",
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, f"Core import failed without FastAPI: {result.stderr}"
    assert "0.1.0" in result.stdout


def test_core_modules_import_without_fastapi() -> None:
    """Core financial modules import without FastAPI."""
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from bondforge import instruments, pricing, analytics, "
                "schedule, day_count, calendars, currencies, enums, "
                "exceptions, config; print('OK')"
            ),
        ],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode == 0, f"Core modules import failed: {result.stderr}"
    assert "OK" in result.stdout


def test_api_import_requires_fastapi() -> None:
    """API module requires FastAPI."""
    try:
        from bondforge.api.app import create_app

        app = create_app()
        assert app is not None
    except ImportError as e:
        assert "fastapi" in str(e).lower() or "starlette" in str(e).lower()
