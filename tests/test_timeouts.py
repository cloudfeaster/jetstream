"""Tests that every job in a workflow jetstream ships or runs sets timeout-minutes."""

from pathlib import Path
from typing import Any, Final

import pytest
import yaml

ROOT: Final[Path] = Path(__file__).parent.parent

# The python pack's nightly-sca.yaml is a fragment that jetstream sync appends to
# core's job, so core's file (which has the timeout) is the one checked.
WORKFLOWS: Final[list[Path]] = sorted(
    [
        *ROOT.glob(".github/workflows/*.yaml"),
        *ROOT.glob("src/jetstream/files/*/.github/workflows/*.yaml"),
        ROOT / "src/jetstream/parts/core/nightly-sca.yaml",
    ],
)


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: str(path.relative_to(ROOT)))
def test_every_job_sets_timeout_minutes(workflow: Path) -> None:
    """Each job in the workflow sets timeout-minutes to a whole number of minutes."""
    data: dict[str, Any] = yaml.safe_load(workflow.read_text())
    jobs: dict[str, Any] = data["jobs"]
    missing: list[str] = [name for name, job in jobs.items() if not isinstance(job.get("timeout-minutes"), int)]
    assert missing == [], f"jobs without timeout-minutes: {missing}"
