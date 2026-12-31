"""Tests for bin/update-uv-floor.sh, run in a throwaway git repo with a fake gh, check-uv-floor.py, jetstream and uv."""

import json
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from . import fake_gh

if TYPE_CHECKING:
    import subprocess

pytestmark: Final[pytest.MarkDecorator] = pytest.mark.integration

SCRIPT: Final[str] = "update-uv-floor.sh"
CORE: Final[str] = "src/jetstream/parts/core/pyproject.toml"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo with the script and the files it changes, committed, and a fake jetstream and uv that change theirs."""
    repo: Path = fake_gh.make_repo(tmp_path, SCRIPT, {CORE: "old\n", "pyproject.toml": "old\n", "uv.lock": "old\n"})
    fake_gh.write_command(tmp_path / "fake-bin" / "jetstream", f'[[ "$*" == sync ]] && cp {CORE} pyproject.toml\n')
    fake_gh.write_command(tmp_path / "fake-bin" / "uv", '[[ "$*" == lock ]] && echo "locked $(cat pyproject.toml)" > uv.lock\n')
    return repo


@pytest.mark.parametrize(
    ("change", "title"),
    [("raise 0.13.5 0.14.0", "fix: raise the uv floor from 0.13.5 to 0.14.0"), ("lower 0.14.2 0.14.0", "fix: lower the uv floor from 0.14.2 to 0.14.0")],
    ids=["raise", "lower"],
)
def test_opens_a_pull_request(repo: Path, change: str, title: str) -> None:
    """A changed floor is synced and locked, then all three files are committed and a pull request opened."""
    fake_gh.write_command(repo / "bin" / "check-uv-floor.py", f'[[ "$*" == --write ]] && echo new > {CORE} && echo "{change}"\n')
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, SCRIPT)
    assert result.returncode == 0, result.stderr
    assert "uv floor: opened #8" in result.stdout
    assert calls[-1].startswith(f"api -X POST repos/{{owner}}/{{repo}}/pulls -f title={title} -f head=uv-floor/update -f base=main ")
    tree: list[dict[str, str]] = json.loads((repo.parent / "gh.log.tree").read_text())["tree"]
    assert {file["path"]: file["content"] for file in tree} == {CORE: "new\n", "pyproject.toml": "new\n", "uv.lock": "locked new\n"}


def test_closes_the_pull_request_when_the_floor_is_fine(repo: Path) -> None:
    """With nothing to change, an open pull request is closed."""
    fake_gh.write_command(repo / "bin" / "check-uv-floor.py", "exit 0\n")
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, SCRIPT, open_pr="7\tfix: old\n")
    assert result.returncode == 0, result.stderr
    assert calls[1:] == ["api --silent -X PATCH repos/{owner}/{repo}/pulls/7 -f state=closed"]


def test_fails_when_the_check_cannot_tell(repo: Path) -> None:
    """If the check fails, so does the script, and an open pull request is left alone."""
    fake_gh.write_command(repo / "bin" / "check-uv-floor.py", "echo '*** no uv' >&2; exit 1\n")
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, SCRIPT, open_pr="7\tfix: old\n")
    assert result.returncode == 1
    assert "*** no uv" in result.stderr
    assert calls == []
