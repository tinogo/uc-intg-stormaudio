"""Checks that the uv version is pinned consistently across the build tooling."""

import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_uv_versions_are_in_sync() -> None:
    dockerfile = (PROJECT_ROOT / "Dockerfile").read_text(encoding="utf-8")
    pre_commit = (PROJECT_ROOT / ".pre-commit-config.yaml").read_text(encoding="utf-8")

    pins = {
        "Dockerfile uv image": re.findall(
            r"^FROM astral/uv:(\S+)", dockerfile, re.MULTILINE
        ),
        "uv-pre-commit rev": re.findall(
            r"repo: https://github\.com/astral-sh/uv-pre-commit\n(?:\s*#.*\n)*\s*rev:\s*(\S+)",
            pre_commit,
        ),
        "pre-commit additional_dependencies": re.findall(r"\buv==([\w.]+)", pre_commit),
    }

    assert all(pins.values()), f"uv pin not found: {pins}"
    assert len({version for found in pins.values() for version in found}) == 1, (
        f"uv versions differ: {pins}"
    )
