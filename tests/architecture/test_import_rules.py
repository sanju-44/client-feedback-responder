"""Fails when any import rule in pyproject.toml ([tool.importlinter]) is broken."""

import shutil
import subprocess


def test_import_rules_hold() -> None:
    lint_imports = shutil.which("lint-imports")
    assert lint_imports, "lint-imports is not installed: run uv sync"

    result = subprocess.run([lint_imports], capture_output=True, text=True, check=False)  # noqa: S603

    assert result.returncode == 0, result.stdout + result.stderr
