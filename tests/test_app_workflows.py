"""Tests of what a workflow jetstream ships does in an org that hasn't set up the GitHub App it runs as."""

from pathlib import Path
from typing import Any, Final

import pytest
import yaml

FILES: Final[Path] = Path(__file__).parent.parent / "src/jetstream/files"
WORKFLOWS: Final[Path] = FILES / "core/.github/workflows"
PRUNE_WORKFLOWS: Final[list[Path]] = sorted(FILES.glob("*/.github/workflows/jetstream-prune-*.yaml"))


@pytest.mark.parametrize(
    ("workflow", "variable"),
    [
        ("jetstream-update.yaml", "JETSTREAM_UPDATE_APP_CLIENT_ID"),
        ("jetstream-sync-dependabot-alerts.yaml", "DEPENDABOT_ALERTS_APP_CLIENT_ID"),
    ],
)
def test_job_is_skipped_only_without_the_apps_client_id(workflow: str, variable: str) -> None:
    """The job's only condition is that the variable its App token step reads is set."""
    data: dict[str, Any] = yaml.safe_load((WORKFLOWS / workflow).read_text())
    (job,) = data["jobs"].values()
    client_ids: list[str] = [step["with"]["client-id"] for step in job["steps"] if "client-id" in step.get("with", {})]
    assert client_ids == [f"${{{{ vars.{variable} }}}}"]
    assert job["if"] == f"vars.{variable} != ''"


@pytest.mark.parametrize("workflow", PRUNE_WORKFLOWS, ids=lambda path: path.stem)
def test_prune_opens_a_pull_request_only_with_the_app(workflow: Path) -> None:
    """With the App, a prune job uses its environment and token to open a pull request; without it, it uses neither, and only checks."""
    variable: str = "vars.JETSTREAM_UPDATE_APP_CLIENT_ID"
    (job,) = yaml.safe_load(workflow.read_text())["jobs"].values()
    script: str = f"uv run --no-sync {workflow.stem.replace('jetstream', 'run', 1)}.sh"
    assert "if" not in job
    assert job["environment"] == f"${{{{ {variable} != '' && 'jetstream-update' || '' }}}}"
    conditions: dict[str, str] = {step.get("run", step.get("uses", "").partition("@")[0]): step["if"] for step in job["steps"] if "if" in step}
    assert conditions == {
        "actions/create-github-app-token": f"{variable} != ''",
        f"{script} --pull-request": f"{variable} != ''",
        script: f"{variable} == ''",
    }
