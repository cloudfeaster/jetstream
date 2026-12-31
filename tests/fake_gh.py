"""A fake gh, and a git repo to run it in, for the tests of the scripts that open a pull request."""

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

BIN: Final[Path] = Path(__file__).parent.parent / "bin"
VENV_BIN: Final[Path] = Path(sys.prefix) / "bin"  # for jq, and run-bot-pull-request.sh

# It logs each call's arguments (the first line of each), keeps the tree it's
# sent, and answers from its environment.
GH: Final[str] = """\
#!/usr/bin/env bash
args="$*"
echo "${args%%$'\\n'*}" >> "${LOG}"
case "${args}" in
    *"pulls?state=open"*) printf "%s" "${OPEN_PR}" ;;
    *"/pulls -f"*) echo 8 ;;
    *"{repo}/commits/"*) echo "${COMMIT}" ;;
    *"git/trees"*) cp "$6" "${LOG}.tree"; echo tree-sha ;;
    *"git/commits"*) echo commit-sha ;;
    *"git/ref/heads"*) [[ -n "${BRANCH_EXISTS}" ]] ;;
esac
"""


def git(repo: Path, *args: str) -> str:
    """Run git in ``repo`` and return its output."""
    return subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=repo, check=True, capture_output=True, text=True).stdout.strip()  # noqa: S603, S607 (only the tests' own arguments)


def make_repo(tmp_path: Path, script: str | None, files: dict[str, str]) -> Path:
    """Return a git repo with ``script``, if it's one in bin/, and ``files``, committed."""
    repo: Path = tmp_path / "repo"
    (repo / "bin").mkdir(parents=True)
    if script is not None:
        shutil.copy(BIN / script, repo / "bin")
    for path, content in files.items():
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(content)
    git(repo, "init", "--quiet")
    git(repo, "add", ".")
    git(repo, "commit", "--quiet", "--no-verify", "-m", "start")
    return repo


def write_command(path: Path, text: str) -> None:
    """Write an executable Bash script."""
    path.parent.mkdir(exist_ok=True)
    path.write_text(text if text.startswith("#!") else f"#!/usr/bin/env bash\n{text}")
    path.chmod(0o755)


def run(repo: Path, script: str | Path, *args: str, open_pr: str = "", commit: str = "", branch_exists: bool = False) -> tuple[subprocess.CompletedProcess[str], list[str]]:
    """Run ``bin/<script>``, or the script at an absolute path, with the fake gh; return its result, and the calls it made to gh that change something.

    ``commit`` is the open pull request's commit: its parent's SHA and its tree's.
    """
    fake_bin: Path = repo.parent / "fake-bin"
    write_command(fake_bin / "gh", GH)
    log: Path = repo.parent / "gh.log"
    log.touch()
    env: dict[str, str] = {
        **os.environ,
        "PATH": f"{fake_bin}:{VENV_BIN}:{os.environ['PATH']}",
        "LOG": str(log),
        "OPEN_PR": open_pr,
        "COMMIT": commit,
        "BRANCH_EXISTS": "yes" if branch_exists else "",
    }
    result: subprocess.CompletedProcess[str] = subprocess.run([repo / "bin" / script, *args], cwd=repo, env=env, check=False, capture_output=True, text=True)  # noqa: S603 (the script under test)
    return result, [line for line in log.read_text().splitlines() if " -X " in line]
