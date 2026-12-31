"""Tests for bin/update-binary-pins.sh, and run-bot-pull-request.sh through it, run in a throwaway git repo with a fake gh and a fake update-binary.py."""

import json
import subprocess
from pathlib import Path
from typing import Final

import pytest

from . import fake_gh
from .fake_gh import git

pytestmark: Final[pytest.MarkDecorator] = pytest.mark.integration

SCRIPT: Final[str] = "update-binary-pins.sh"
D2: Final[str] = "d2: 0.10.1 -> 0.11.0"
MADO: Final[str] = "mado: 0.4.0 -> 0.5.0"
D2_TITLE: Final[str] = "fix: bump d2 from 0.10.1 to 0.11.0"


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo with the script and a binaries.toml, committed."""
    return fake_gh.make_repo(tmp_path, SCRIPT, {"binaries.toml": "old\n"})


def run(repo: Path, bumps: list[str], *, fails: bool = False, open_pr: str = "", commit: str = "", branch_exists: bool = False) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run the script with an update-binary.py that makes ``bumps``."""
    fake_gh.write_command(repo / "bin" / "update-binary.py", "".join(f'echo "{bump}"; echo new > binaries.toml\n' for bump in bumps) + f"exit {int(fails)}\n")
    return fake_gh.run(repo, SCRIPT, open_pr=open_pr, commit=commit, branch_exists=branch_exists)


@pytest.mark.parametrize(
    ("bumps", "title"),
    [([D2], D2_TITLE), ([D2, MADO], "fix: bump binary tools (d2 0.11.0, mado 0.5.0)")],
    ids=["one-tool", "several-tools"],
)
@pytest.mark.parametrize("fails", [False, True], ids=["all-bumped", "another-tool-failed"])
def test_opens_a_pull_request(repo: Path, bumps: list[str], title: str, *, fails: bool) -> None:
    """The new binaries.toml is committed on HEAD to a new branch, and a pull request opened; if another tool failed, the script fails after that."""
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, bumps, fails=fails)
    assert result.returncode == int(fails), result.stderr
    assert calls[1:] == [
        f"api -X POST repos/{{owner}}/{{repo}}/git/commits -f message={title} -f tree=tree-sha -f parents[]={git(repo, 'rev-parse', 'HEAD')} --jq .sha",
        "api --silent -X POST repos/{owner}/{repo}/git/refs -f ref=refs/heads/binary-pins/update -f sha=commit-sha",
        f"api -X POST repos/{{owner}}/{{repo}}/pulls -f title={title} -f head=binary-pins/update -f base=main -f body=Bumps the binary tools pinned in `binaries.toml` that are behind a release at least 7 days old:",
    ]
    assert json.loads((repo.parent / "gh.log.tree").read_text()) == {
        "base_tree": git(repo, "rev-parse", "HEAD^{tree}"),
        "tree": [{"path": "binaries.toml", "mode": "100644", "type": "blob", "content": "new\n"}],
    }


@pytest.mark.parametrize("title", [D2_TITLE, "fix: bump d2 from 0.10.1 to 0.10.2"], ids=["main-moved-on", "newer-release"])
def test_updates_the_open_pull_request(repo: Path, title: str) -> None:
    """An open pull request on an older commit, or for an older release, has its branch reset and its title and body replaced."""
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, [D2], open_pr=f"7\t{title}\n", commit="older tree", branch_exists=True)
    assert result.returncode == 0, result.stderr
    assert calls[2] == "api --silent -X PATCH repos/{owner}/{repo}/git/refs/heads/binary-pins/update -f sha=commit-sha -F force=true"
    assert calls[3].startswith(f"api --silent -X PATCH repos/{{owner}}/{{repo}}/pulls/7 -f title={D2_TITLE} ")


def test_leaves_a_pull_request_that_is_already_up_to_date(repo: Path) -> None:
    """An open pull request that makes the same change, on the commit checked out, is left as it is."""
    head: str = git(repo, "rev-parse", "HEAD")
    (repo / "binaries.toml").write_text("new\n")
    git(repo, "add", "binaries.toml")
    tree: str = git(repo, "write-tree")
    git(repo, "reset", "--quiet", "--hard")
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, [D2], open_pr=f"7\t{D2_TITLE}\n", commit=f"{head} {tree}")
    assert result.returncode == 0, result.stderr
    assert "#7 already makes this change" in result.stdout
    assert calls == []


def test_updates_a_pull_request_with_the_same_title_but_another_change(repo: Path) -> None:
    """The title doesn't say everything a change does, so a pull request on the commit checked out is still updated if its files differ."""
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, [D2], open_pr=f"7\t{D2_TITLE}\n", commit=f"{git(repo, 'rev-parse', 'HEAD')} other-tree", branch_exists=True)
    assert result.returncode == 0, result.stderr
    assert "binary pins: updated #7" in result.stdout
    assert calls != []


@pytest.mark.parametrize(
    ("open_pr", "fails", "changes"),
    [("7\tfix: old\n", False, 2), ("", False, 0), ("7\tfix: old\n", True, 0)],
    ids=["closes-it", "none-open", "left-open-when-a-tool-failed"],
)
def test_nothing_to_bump(repo: Path, open_pr: str, changes: int, *, fails: bool) -> None:
    """With nothing to bump, an open pull request gets a comment and is closed, unless a tool failed, since it may be for that tool."""
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, [], fails=fails, open_pr=open_pr)
    assert result.returncode == int(fails), result.stderr
    assert len(calls) == changes
    if changes:
        assert calls[0].startswith("api --silent -X POST repos/{owner}/{repo}/issues/7/comments ")
        assert calls[1] == "api --silent -X PATCH repos/{owner}/{repo}/pulls/7 -f state=closed"
