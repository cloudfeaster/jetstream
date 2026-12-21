"""Tests for bin/update-binary-pins.sh, run in a throwaway git repo with a fake gh and a fake update-binary.py."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

pytestmark = pytest.mark.integration

SCRIPT: Final[Path] = Path(__file__).parent.parent / "bin" / "update-binary-pins.sh"
VENV_BIN: Final[Path] = Path(sys.prefix) / "bin"  # for jq
D2: Final[str] = "d2: 0.10.1 -> 0.11.0"
MADO: Final[str] = "mado: 0.4.0 -> 0.5.0"
D2_TITLE: Final[str] = "fix: bump d2 from 0.10.1 to 0.11.0"

# A fake gh: it logs each call's arguments (the first line of each), keeps the
# tree it's sent, and answers from its environment.
GH: Final[str] = """\
#!/usr/bin/env bash
args="$*"
echo "${args%%$'\\n'*}" >> "${LOG}"
case "${args}" in
    *"pulls?state=open"*) printf "%s" "${OPEN_PR}" ;;
    *"/commits/binary-pins/update"*) echo "${PARENT}" ;;
    *"git/trees"*) cp "$6" "${LOG}.tree"; echo tree-sha ;;
    *"git/commits"*) echo commit-sha ;;
    *"git/ref/heads"*) [[ -n "${BRANCH_EXISTS}" ]] ;;
esac
"""


def git(repo: Path, *args: str) -> str:
    """Run git in ``repo`` and return its output."""
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603, S607 (only the tests' own arguments)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo with the script and a binaries.toml, committed."""
    folder: Path = tmp_path / "repo"
    (folder / "bin").mkdir(parents=True)
    shutil.copy(SCRIPT, folder / "bin")
    (folder / "binaries.toml").write_text("old\n")
    git(folder, "init", "--quiet")
    git(folder, "add", ".")
    git(folder, "commit", "--quiet", "--no-verify", "-m", "start")
    return folder


def run(repo: Path, bumps: list[str], *, fails: bool = False, open_pr: str = "", parent: str = "", branch_exists: bool = False) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run the script with an update-binary.py that makes ``bumps``; return its result, and the calls it made to gh that change something."""
    fake_bin: Path = repo.parent / "fake-bin"
    fake_bin.mkdir()
    (fake_bin / "gh").write_text(GH)
    (fake_bin / "gh").chmod(0o755)
    update: Path = repo / "bin" / "update-binary.py"
    update.write_text("#!/usr/bin/env bash\n" + "".join(f'echo "{bump}"; echo new > binaries.toml\n' for bump in bumps) + f"exit {int(fails)}\n")
    update.chmod(0o755)
    log: Path = repo.parent / "gh.log"
    env: dict[str, str] = {
        **os.environ,
        "PATH": f"{fake_bin}:{VENV_BIN}:{os.environ['PATH']}",
        "LOG": str(log),
        "OPEN_PR": open_pr,
        "PARENT": parent,
        "BRANCH_EXISTS": "yes" if branch_exists else "",
    }
    result: subprocess.CompletedProcess[str] = subprocess.run([repo / "bin" / SCRIPT.name], cwd=repo, env=env, check=False, capture_output=True, text=True)  # noqa: S603 (the script under test)
    return result, [line for line in log.read_text().splitlines() if " -X " in line]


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
    result, calls = run(repo, [D2], open_pr=f"7\t{title}\n", parent="older", branch_exists=True)
    assert result.returncode == 0, result.stderr
    assert calls[2] == "api --silent -X PATCH repos/{owner}/{repo}/git/refs/heads/binary-pins/update -f sha=commit-sha -F force=true"
    assert calls[3].startswith(f"api --silent -X PATCH repos/{{owner}}/{{repo}}/pulls/7 -f title={D2_TITLE} ")


def test_leaves_a_pull_request_that_is_already_up_to_date(repo: Path) -> None:
    """An open pull request for the same bump, on the commit checked out, is left as it is."""
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = run(repo, [D2], open_pr=f"7\t{D2_TITLE}\n", parent=git(repo, "rev-parse", "HEAD"))
    assert result.returncode == 0, result.stderr
    assert "#7 already makes this change" in result.stdout
    assert calls == []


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
