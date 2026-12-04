"""Unit tests for package foundation."""

import bondforge


def test_package_version():
    """Test that package version is exposed correctly."""
    assert bondforge.__version__ == "0.1.0"


def test_package_imports():
    """Test that core modules can be imported."""
    from bondforge import config, enums, exceptions

    assert exceptions is not None
    assert enums is not None
    assert config is not None
