"""Tests that every job in jetstream's own workflows starts by monitoring its network connections."""

from pathlib import Path
from typing import Any, Final

import pytest
import yaml

ROOT: Final[Path] = Path(__file__).parent.parent

# Not the jetstream-*.yaml ones: jetstream sync writes those, for private repos too.
WORKFLOWS: Final[list[Path]] = sorted(path for path in ROOT.glob(".github/workflows/*.yaml") if not path.name.startswith("jetstream-"))


@pytest.mark.parametrize("workflow", WORKFLOWS, ids=lambda path: path.stem)
def test_every_job_starts_with_harden_runner(workflow: Path) -> None:
    """Each job's first step is Harden-Runner, which sets egress-policy, since its default is to block."""
    jobs: dict[str, Any] = yaml.safe_load(workflow.read_text())["jobs"]
    for name, job in jobs.items():
        first: dict[str, Any] = job["steps"][0]
        assert first.get("uses", "").startswith("step-security/harden-runner@"), name
        assert first["with"]["egress-policy"] in {"audit", "block"}, name
