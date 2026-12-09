# SPDX-License-Identifier: MIT
from __future__ import annotations

import re
from typing import TYPE_CHECKING

import yaml
from click.testing import CliRunner

from zensical import version
from zensical.main import cli

if TYPE_CHECKING:
    from pathlib import Path


def test_scaffold_pins_actions_and_separates_privileges(tmp_path: Path) -> None:
    destination = tmp_path / "project"
    result = CliRunner().invoke(cli, ["new", str(destination)])
    assert result.exit_code == 0, result.output
    workflow_path = destination / ".github/workflows/docs.yml"
    workflow = yaml.safe_load(workflow_path.read_text(encoding="utf-8"))
    assert workflow["permissions"] == {}
    jobs = workflow["jobs"]
    assert jobs["build"]["permissions"] == {"contents": "read", "pages": "read"}
    assert jobs["deploy"]["permissions"] == {
        "pages": "write",
        "id-token": "write",
    }
    assert jobs["deploy"]["needs"] == "build"
    assert any(
        step.get("with", {}).get("persist-credentials") is False
        for step in jobs["build"]["steps"]
    )
    for job in jobs.values():
        for step in job["steps"]:
            if "uses" in step:
                assert re.fullmatch(r"[^@]+@[a-f0-9]{40}", step["uses"])
    assert f"zensical=={version()}" in workflow_path.read_text(encoding="utf-8")
    assert "__ZENSICAL_VERSION__" not in workflow_path.read_text(encoding="utf-8")
