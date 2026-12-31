"""Tests for the run-prune-*.sh scripts' --pull-request, run in a throwaway git repo with a fake gh.

Each script runs from a folder of its own, not .venv/bin, because it looks for
its tools beside it first: there, a fake trivy, pip-audit or jetstream is found
before the real one.
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Final

import pytest

from . import fake_gh

pytestmark: Final[pytest.MarkDecorator] = pytest.mark.integration

BIN: Final[Path] = Path(__file__).parent.parent / "src" / "jetstream" / "bin"
OPEN_PR: Final[str] = "7\tchore: old\n"
CLOSE: Final[str] = "api --silent -X PATCH repos/{owner}/{repo}/pulls/7 -f state=closed"
PRUNE_ERROR: Final[int] = 2

# Each scanner, the file its exceptions are in, and a report that finds only CVE-2024-1.
SCANNERS: Final[dict[str, tuple[str, dict[str, object]]]] = {
    "trivy": ("trivyignore", {"Results": [{"Vulnerabilities": [{"VulnerabilityID": "CVE-2024-1"}]}]}),
    "pip-audit": ("pip-audit-ignore", {"dependencies": [{"name": "a", "vulns": [{"id": "PYSEC-1", "aliases": ["CVE-2024-1"]}]}]}),
}


def install(tmp_path: Path, name: str) -> Path:
    """Copy the prune script ``name``, and the one it opens a pull request with, beside the fake commands, and return its path."""
    folder: Path = tmp_path / "fake-bin"
    folder.mkdir(exist_ok=True)
    for script in (name, "run-bot-pull-request.sh"):
        (source,) = BIN.glob(f"*/{script}")
        shutil.copy(source, folder)
    return folder / name


def install_scanner(tmp_path: Path, scanner: str, *, works: bool = True) -> Path:
    """Install the prune script for ``scanner``, with a fake scanner that writes its report, or fails."""
    report: str = json.dumps(SCANNERS[scanner][1])
    text: str = f'while [[ "$1" != --output ]]; do shift; done\necho \'{report}\' > "$2"\n' if works else "exit 1\n"
    fake_gh.write_command(tmp_path / "fake-bin" / scanner, text)
    fake_gh.write_command(tmp_path / "fake-bin" / "uv", "exit 0\n")  # run-prune-pip-audit-ignore.sh's uv export
    return install(tmp_path, f"run-prune-{SCANNERS[scanner][0]}.sh")


def committed(repo: Path) -> dict[str, str]:
    """Return the files the script committed through the fake gh, by path."""
    files: list[dict[str, str]] = json.loads((repo.parent / "gh.log.tree").read_text())["tree"]
    contents: dict[str, str] = {file["path"]: file["content"] for file in files}
    assert len(contents) == len(files), "a path is in the tree twice"
    return contents


@pytest.mark.parametrize("scanner", SCANNERS)
@pytest.mark.parametrize(
    ("redundant", "title"),
    [(["CVE-2000-1"], "chore: remove the redundant {} exception for CVE-2000-1"), (["CVE-2000-1", "CVE-2000-2"], "chore: remove 2 redundant {} exceptions")],
    ids=["one", "several"],
)
def test_removes_redundant_exceptions(tmp_path: Path, scanner: str, redundant: list[str], title: str) -> None:
    """The redundant exceptions' lines are removed in a pull request, and the one still needed stays."""
    name: str = SCANNERS[scanner][0]
    kept: str = "# a comment\nCVE-2024-1 exp:2099-01-01  # why\n"
    repo: Path = fake_gh.make_repo(tmp_path, None, {"pyproject.toml": "", f".{name}": kept + "".join(f"{entry} exp:2099-01-01\n" for entry in redundant)})
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install_scanner(tmp_path, scanner), "--pull-request")
    assert result.returncode == 0, result.stderr
    assert f"jetstream prune {name}: opened #8" in result.stdout
    assert calls[-1].startswith(f"api -X POST repos/{{owner}}/{{repo}}/pulls -f title={title.format(scanner)} -f head=jetstream/prune-{name} -f base=main ")
    assert committed(repo) == {f".{name}": kept}


@pytest.mark.parametrize(("scanner", "pack"), [("trivy", "core"), ("pip-audit", "python")])
def test_removes_jetstreams_own_exception_from_its_source(tmp_path: Path, scanner: str, pack: str) -> None:
    """In jetstream, an exception it ships is removed from its source, then synced, in a fix, so it's released; the repo's own goes too."""
    name: str = SCANNERS[scanner][0]
    synced: str = f".jetstream/{name}"
    source: str = f"src/jetstream/files/{pack}/{synced}"
    entry: str = "CVE-2000-1 exp:2099-01-01\n"
    repo: Path = fake_gh.make_repo(tmp_path, None, {"pyproject.toml": 'name = "cloudfeaster-jetstream"\n', source: f"# ships\n{entry}", synced: f"# ships\n{entry}", f".{name}": f"# own\n{entry}"})
    fake_gh.write_command(tmp_path / "fake-bin" / "jetstream", f'[[ "$*" == sync ]] && cp {source} {synced}\n')
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install_scanner(tmp_path, scanner), "--pull-request")
    assert result.returncode == 0, result.stderr
    assert f" -f title=fix: remove 2 redundant {scanner} exceptions " in calls[-1]
    assert committed(repo) == {source: "# ships\n", synced: "# ships\n", f".{name}": "# own\n"}


@pytest.mark.parametrize("scanner", SCANNERS)
@pytest.mark.parametrize("exceptions", ["CVE-2024-1 exp:2099-01-01\n", "# none\n"], ids=["still-needed", "none"])
def test_closes_the_pull_request_when_nothing_is_redundant(tmp_path: Path, scanner: str, exceptions: str) -> None:
    """With no redundant exception, whether or not there are others, an open pull request gets a comment and is closed."""
    repo: Path = fake_gh.make_repo(tmp_path, None, {"pyproject.toml": "", f".{SCANNERS[scanner][0]}": exceptions})
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install_scanner(tmp_path, scanner), "--pull-request", open_pr=OPEN_PR)
    assert result.returncode == 0, result.stderr
    assert calls[1:] == [CLOSE]


@pytest.mark.parametrize("scanner", SCANNERS)
def test_fails_when_the_scan_fails(tmp_path: Path, scanner: str) -> None:
    """If the scanner writes no report, the script fails, and leaves an open pull request alone."""
    repo: Path = fake_gh.make_repo(tmp_path, None, {"pyproject.toml": "", f".{SCANNERS[scanner][0]}": "CVE-2000-1 exp:2099-01-01\n"})
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install_scanner(tmp_path, scanner, works=False), "--pull-request", open_pr=OPEN_PR)
    assert result.returncode != 0
    assert calls == []


def project(tmp_path: Path, uv_table: str) -> Path:
    """Return a repo with a locked project that depends on flask 3.0.0 (which needs Jinja2>=3.1.2), with ``uv_table``."""
    python: str = f"=={sys.version_info.major}.{sys.version_info.minor}.*"
    pyproject: str = f'[project]\nname = "a"\nversion = "0"\nrequires-python = "{python}"\ndependencies = ["flask==3.0.0"]\n\n[tool.uv]\n{uv_table}'
    repo: Path = fake_gh.make_repo(tmp_path, None, {"pyproject.toml": pyproject})
    subprocess.run(["uv", "lock", "--quiet"], cwd=repo, check=True)  # noqa: S607 (uv from PATH, as people run it)
    fake_gh.git(repo, "add", "uv.lock")
    fake_gh.git(repo, "commit", "--quiet", "--no-verify", "-m", "lock")
    return repo


def test_removes_redundant_constraints_but_keeps_one_of_two_duplicates(tmp_path: Path) -> None:
    """A floor flask already requires is removed. Of two equal floors, each is redundant only because of the other, so one stays."""
    repo: Path = project(tmp_path, 'constraint-dependencies = [\n    "jinja2>=3.1.2",  # old\n    "jinja2>=3.1.6",  # first\n    "jinja2>=3.1.6",  # second\n]\n')
    before: str = (repo / "pyproject.toml").read_text()
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install(tmp_path, "run-prune-constraints.sh"), "--pull-request")
    assert result.returncode == 0, result.stdout + result.stderr
    assert " -f title=chore: remove 2 redundant uv constraints -f head=jetstream/prune-constraints " in calls[-1]
    files: dict[str, str] = committed(repo)
    assert files["pyproject.toml"] == before.replace('    "jinja2>=3.1.2",  # old\n    "jinja2>=3.1.6",  # first\n', "")
    assert files["uv.lock"] == (repo / "uv.lock").read_text()
    subprocess.run(["uv", "lock", "--quiet", "--locked"], cwd=repo, check=True)  # noqa: S607 (uv from PATH, as people run it)


def test_removes_a_redundant_override(tmp_path: Path) -> None:
    """An override for a package locked at an old release is removed, and the project locked again without it."""
    repo: Path = project(tmp_path, 'exclude-newer = "7 days"\nexclude-newer-package = { flask = "2026-11-19T00:00:00Z" }\n')
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install(tmp_path, "run-prune-exclude-newer-package.sh"), "--pull-request")
    assert result.returncode == 0, result.stdout + result.stderr
    assert " -f title=chore: remove the redundant exclude-newer-package override for flask -f head=jetstream/prune-exclude-newer-package " in calls[-1]
    assert "exclude-newer-package" not in committed(repo)["pyproject.toml"]
    subprocess.run(["uv", "lock", "--quiet", "--locked"], cwd=repo, check=True)  # noqa: S607 (uv from PATH, as people run it)


@pytest.mark.parametrize(
    ("script", "uv_table"),
    [("constraints", 'constraint-dependencies = ["jinja2>=3.1.6"]\n'), ("constraints", ""), ("exclude-newer-package", "")],
    ids=["constraint-still-needed", "no-constraints", "no-overrides"],
)
def test_closes_the_pull_request_when_no_entry_is_redundant(tmp_path: Path, script: str, uv_table: str) -> None:
    """With no redundant entry, whether or not there are others, an open pull request is closed."""
    repo: Path = project(tmp_path, uv_table)
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install(tmp_path, f"run-prune-{script}.sh"), "--pull-request", open_pr=OPEN_PR)
    assert result.returncode == 0, result.stdout + result.stderr
    assert calls[1:] == [CLOSE]


def test_fails_when_the_lock_is_out_of_date(tmp_path: Path) -> None:
    """If the entries can't be checked, the script fails, and leaves an open pull request alone."""
    repo: Path = project(tmp_path, 'constraint-dependencies = ["jinja2>=3.1.6"]\n')
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace("flask==3.0.0", "flask==3.0.1"))
    result: subprocess.CompletedProcess[str]
    calls: list[str]
    result, calls = fake_gh.run(repo, install(tmp_path, "run-prune-constraints.sh"), "--pull-request", open_pr=OPEN_PR)
    assert result.returncode == PRUNE_ERROR, result.stdout + result.stderr
    assert calls == []
