"""Architecture enforcement.

These tests fail the CI if any cognitive layer takes a forbidden dependency.
They complement (and back) the static import-linter check.
"""

from __future__ import annotations

import importlib
import pkgutil
import shutil
import subprocess

import pytest

import wyckoff_cog


def test_import_linter_contracts_pass() -> None:
    """Run `lint-imports` and fail if any contract is violated."""
    binary = shutil.which("lint-imports")
    if binary is None:
        pytest.skip("lint-imports binary not on PATH")
    result = subprocess.run(  # noqa: S603
        [binary],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        pytest.fail(f"import-linter failed:\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}")


@pytest.mark.parametrize(
    "module_path",
    [
        "wyckoff_cog",
        "wyckoff_cog.core",
        "wyckoff_cog.core.clock",
        "wyckoff_cog.core.event_bus",
        "wyckoff_cog.core.events",
        "wyckoff_cog.core.logging",
        "wyckoff_cog.core.replay",
        "wyckoff_cog.core.types",
        "wyckoff_cog.core.validation",
        "wyckoff_cog.market_data",
        "wyckoff_cog.market_data.events",
        "wyckoff_cog.market_data.historical",
        "wyckoff_cog.market_data.models",
        "wyckoff_cog.market_data.normalizer",
        "wyckoff_cog.market_data.validator",
        "wyckoff_cog.config",
    ],
)
def test_module_imports_cleanly(module_path: str) -> None:
    """Every module imports without raising."""
    importlib.import_module(module_path)


def test_all_subpackages_have_init() -> None:
    """Every subpackage exposes an __init__.py (no implicit namespace packages)."""
    for _, name, is_pkg in pkgutil.walk_packages(wyckoff_cog.__path__, prefix="wyckoff_cog."):
        if is_pkg:
            mod = importlib.import_module(name)
            assert mod.__file__ is not None, f"{name} has no __init__"
