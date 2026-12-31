"""Tests for ``[tool.jetstream] harden-runner``, and that every job in jetstream's own workflows starts with Harden-Runner."""

from pathlib import Path
from typing import Any, Final

import pytest
import yaml

from jetstream import cli, sync

ROOT: Final[Path] = Path(__file__).parent.parent
ACTION: Final[str] = "step-security/harden-runner@"
PYPROJECT: Final[str] = f"""\
[project]
name = "example"
version = "0.0.0"
requires-python = "=={sync.PYTHONS[-1]}.*"

[tool.jetstream]
packs = ["core"]
"""


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Return a repo selecting the core pack, never synced, as the current directory."""
    (tmp_path / ".git").mkdir()
    (tmp_path / "pyproject.toml").write_text(PYPROJECT)
    monkeypatch.chdir(tmp_path)
    return tmp_path


def assert_every_job_starts_with_harden_runner(workflow: str) -> None:
    """Fail unless each job's first step, and no other, is Harden-Runner, with egress-policy set, since its default is to block."""
    jobs: dict[str, Any] = yaml.safe_load(workflow)["jobs"]
    for name, job in jobs.items():
        assert [step.get("uses", "").startswith(ACTION) for step in job["steps"]] == [True] + [False] * (len(job["steps"]) - 1), name
        assert job["steps"][0]["with"]["egress-policy"] in {"audit", "block"}, name


@pytest.mark.parametrize("workflow", sorted(ROOT.glob(".github/workflows/*.yaml")), ids=lambda path: path.stem)
def test_every_job_jetstream_runs_starts_with_harden_runner(workflow: Path) -> None:
    """Each job in this repo's workflows, its own and the ones sync writes, starts with Harden-Runner."""
    assert_every_job_starts_with_harden_runner(workflow.read_text())


@pytest.mark.parametrize("exclusive", sync.EXCLUSIVE)
def test_the_setting_adds_harden_runner_to_every_job(exclusive: str) -> None:
    """With the setting on, each job of every workflow jetstream ships starts with Harden-Runner, and no other file changes."""
    packs: tuple[str, ...] = ("core", "python", exclusive)
    off: dict[str, sync.Owned] = sync.expected(packs).files
    on: dict[str, sync.Owned] = sync.expected(packs, harden_runner=True).files
    workflows: set[str] = {path for path in on if path.startswith(f"{sync.WORKFLOWS_DIR}/")}
    assert {path for path in on if on[path] != off.get(path)} == workflows
    for path in workflows:
        assert_every_job_starts_with_harden_runner(on[path].content.decode())


def test_no_workflow_names_harden_runner_by_default() -> None:
    """With the setting off, no workflow has the action at all: a condition on its step wouldn't do, since GitHub runs an action's pre hook whatever the condition is."""
    for path, file in sync.expected(sync.PACKS).files.items():
        if path.startswith(f"{sync.WORKFLOWS_DIR}/"):
            assert ACTION.encode() not in file.content, path


@pytest.mark.parametrize(("value", "monitored"), [(None, False), ("false", False), ("true", True)])
def test_sync_follows_the_setting(repo: Path, value: str | None, *, monitored: bool) -> None:
    """Sync adds the step only if the repo sets harden-runner = true, and check then passes."""
    if value is not None:
        (repo / "pyproject.toml").write_text(f"{PYPROJECT}harden-runner = {value}\n")
    assert cli.main(["sync"]) == cli.EXIT_OK
    assert (ACTION in (repo / sync.WORKFLOWS_DIR / "jetstream-lint.yaml").read_text()) is monitored
    assert cli.main(["check"]) == cli.EXIT_OK


def test_turning_the_setting_off_needs_a_sync(repo: Path) -> None:
    """Check fails until sync has taken the step out, as when a public repo goes private."""
    (repo / "pyproject.toml").write_text(f"{PYPROJECT}harden-runner = true\n")
    sync.sync(repo)
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace("harden-runner = true", "harden-runner = false"))
    assert f"{sync.WORKFLOWS_DIR}/jetstream-lint.yaml differs from what jetstream writes" in sync.check(repo)
    sync.sync(repo)
    assert ACTION not in (repo / sync.WORKFLOWS_DIR / "jetstream-lint.yaml").read_text()


@pytest.mark.parametrize("command", ["sync", "check"])
@pytest.mark.parametrize("value", ['"true"', "1"])
def test_a_wrong_value_is_an_error(repo: Path, capsys: pytest.CaptureFixture[str], command: str, value: str) -> None:
    """A value that isn't true or false fails sync and check, rather than counting as off."""
    (repo / "pyproject.toml").write_text(f"{PYPROJECT}harden-runner = {value}\n")
    assert cli.main([command]) == cli.EXIT_ERROR
    assert "[tool.jetstream] harden-runner must be true or false" in capsys.readouterr().err
