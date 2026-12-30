"""Tests that a workflow jetstream ships is skipped in an org that hasn't set up the GitHub App it runs as."""

from pathlib import Path
from typing import Any, Final

import pytest
import yaml

WORKFLOWS: Final[Path] = Path(__file__).parent.parent / "src/jetstream/files/core/.github/workflows"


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
