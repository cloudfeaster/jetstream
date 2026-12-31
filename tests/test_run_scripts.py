"""Tests for the core pack's run-*.sh scripts, each run in a throwaway git repo.

The scripts are run from this .venv/bin, with a PATH that doesn't include it,
to check that each one finds the tools installed next to it.
"""

import datetime as dt
import functools
import json
import os
import re
import shutil
import subprocess
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest

if TYPE_CHECKING:
    from jetstream import npm_licenses

ROOT: Final[Path] = Path(__file__).parent.parent
VENV_BIN: Final[Path] = Path(sys.prefix) / "bin"
CORE_FILES: Final[Path] = ROOT / "src" / "jetstream" / "files" / "core"
CORE_PARTS: Final[Path] = ROOT / "src" / "jetstream" / "parts" / "core"
PYTHON_PARTS: Final[Path] = ROOT / "src" / "jetstream" / "parts" / "python"
# Where git's own programs are. Apple's git can't find them when it's run through
# system_path's link to it, if the tests run in a git hook, whose PATH has git's
# exec path first.
GIT_EXEC_PATH: Final[str] = subprocess.run(["git", "--exec-path"], check=True, capture_output=True, text=True).stdout.strip()  # noqa: S607 (git from PATH, as people run it)
# The requires-python of a repo on the Python the tests run on, so uv needs no other.
THIS_PYTHON: Final[str] = f"=={sys.version_info.major}.{sys.version_info.minor}.*"
# run(repo, "run-<tool>.sh", *args) runs a script in repo.
type Run = Callable[..., subprocess.CompletedProcess[str]]

# The system commands the scripts may use. Tests run the scripts with only
# these on PATH, so a tool installed on this machine can't stand in for the
# one jetstream installs.
SYSTEM_COMMANDS: Final[tuple[str, ...]] = (
    "bash",
    "basename",
    "cat",
    "cmp",
    "cp",
    "date",
    "dirname",
    "env",
    "git",
    "grep",
    "mkdir",
    "ln",
    "mktemp",
    "node",  # run-lychee.sh reads the site's Astro config
    "rm",
    "rmdir",
    "sed",
    "uv",
)


def test_installed_scripts_match_their_source() -> None:
    """The scripts these tests run, in .venv/bin, are the ones in src/jetstream/bin: after editing one, `uv sync` installs it."""
    stale: list[str] = []
    for script in sorted((ROOT / "src" / "jetstream" / "bin").glob("*/*.sh")):
        installed: Path = VENV_BIN / script.name
        if not installed.is_file() or installed.read_bytes() != script.read_bytes():
            stale.append(script.name)
    assert not stale, f"run `uv sync`: .venv/bin has no copy, or an older copy, of {', '.join(stale)}, so the tests would check that, not your change"


def git(repo: Path, *args: str) -> str:
    """Run git in ``repo`` and return its output."""
    result: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603 (only the tests' own arguments)
        ["git", *args],  # noqa: S607 (git from PATH, as people run it)
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout


@pytest.fixture(scope="session")
def system_path(tmp_path_factory: pytest.TempPathFactory) -> str:
    """Return a PATH with only links to SYSTEM_COMMANDS."""
    bin_dir: Path = tmp_path_factory.mktemp("system-bin")
    for command in SYSTEM_COMMANDS:
        found: str | None = shutil.which(command)
        assert found is not None, command
        (bin_dir / command).symlink_to(found)
    return str(bin_dir)


@pytest.fixture
def run(system_path: str) -> Run:
    """Return ``run_script`` with this session's restricted PATH."""
    return functools.partial(run_script, system_path)


def run_script(system_path: str, repo: Path, script: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run ``.venv/bin/<script>`` in ``repo``, with only SYSTEM_COMMANDS on PATH and git's system config ignored."""
    env: dict[str, str] = {
        "PATH": system_path,
        "HOME": str(repo.parent),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_EXEC_PATH": GIT_EXEC_PATH,
    }
    return subprocess.run(  # noqa: S603 (only the tests' own arguments)
        [str(VENV_BIN / script), *args],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,
    )


def add(repo: Path, files: dict[str, str]) -> None:
    """Write ``files`` into ``repo``, by path, and stage them."""
    for name, content in files.items():
        path: Path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    git(repo, "add", "--", *files)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo on branch ``work`` with the core pack's owned config files."""
    repo: Path = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet", "--initial-branch=work")
    git(repo, "config", "user.name", "A Developer")
    git(repo, "config", "user.email", "dev@example.com")
    git(repo, "config", "commit.gpgsign", "false")
    for owned in CORE_FILES.iterdir():
        if owned.is_file():  # the config files, not the workflow, which would change what zizmor sees
            shutil.copy(owned, repo / owned.name)
    git(repo, "add", ".")
    return repo


# --- yamllint


def test_yamllint_passes_good_yaml(repo: Path, run: Run) -> None:
    """A valid YAML file passes jetstream's strict yamllint."""
    add(repo, {"a.yaml": "---\nkey: value\n"})
    assert run(repo, "run-yamllint.sh").returncode == 0


def test_yamllint_fails_bad_yaml(repo: Path, run: Run) -> None:
    """A duplicated key fails, for a *.yml file too."""
    add(repo, {"a.yml": "---\nkey: value\nkey: again\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-yamllint.sh")
    assert result.returncode != 0
    assert "duplication of key" in result.stdout


# --- json-lint


@pytest.mark.parametrize("content", ['{\n  "key": [\n    1,\n    2\n  ]\n}\n', "[]\n", "false\n", "null\n"])
def test_json_lint_passes_jq_formatted_json(repo: Path, run: Run, content: str) -> None:
    """JSON formatted as jq formats it passes, whatever its one value is."""
    add(repo, {"a.json": content})
    assert run(repo, "run-json-lint.sh").returncode == 0


@pytest.mark.parametrize(
    ("content", "message"),
    [
        ('{"key": [1, 2]}\n', "Unformatted JSON: a.json"),
        ('{\n  "key": 1\n}', "Unformatted JSON: a.json"),  # no final newline
        ('{"key": }\n', "Invalid JSON: a.json"),
        ("{}\n{}\n", "Invalid JSON: a.json (it must have exactly one value)"),
        ("", "Invalid JSON: a.json (it must have exactly one value)"),
    ],
)
def test_json_lint_fails(repo: Path, run: Run, content: str, message: str) -> None:
    """Compact JSON, JSON with no final newline, invalid JSON, more than one value and an empty file each fail, naming the file."""
    add(repo, {"a.json": content})
    result: subprocess.CompletedProcess[str] = run(repo, "run-json-lint.sh")
    assert result.returncode == 1
    assert message in result.stderr


def test_json_lint_checks_a_web_app_manifest(repo: Path, run: Run) -> None:
    """A web app manifest (*.webmanifest) is JSON, so it's checked too."""
    add(repo, {"public/manifest.webmanifest": '{"name": "Site"}\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-json-lint.sh")
    assert result.returncode == 1
    assert "Unformatted JSON: public/manifest.webmanifest" in result.stderr


def test_json_lint_skips_jsonlintignore_patterns(repo: Path, run: Run) -> None:
    """A JSONC file under .vscode, skipped by .jsonlintignore, passes."""
    add(repo, {".vscode/settings.json": '{\n  // a comment\n  "key": 1,\n}\n'})
    assert run(repo, "run-json-lint.sh").returncode == 0


# --- forbid-file-types


def test_forbid_file_types_names_each_tracked_file(repo: Path, run: Run) -> None:
    """Tracked files of jetstream's types and the repo's own fail, each named, except those allowed; an untracked one passes."""
    config: str = '[tool.jetstream.forbid-file-types]\nextend = ["*.feather"]\nallow = ["tests/fixtures/*.csv"]\n'
    add(repo, {"pyproject.toml": config, "tests/fixtures/ok.csv": "a\n", "docs/My REPORT.PDF": "x", "x.feather": "x"})
    (repo / "untracked.csv").write_text("a\n")
    result: subprocess.CompletedProcess[str] = run(repo, "run-forbid-file-types.sh")
    assert result.returncode == 1
    named: list[str] = [line for line in result.stderr.splitlines() if line.startswith("Forbidden file type: ")]
    assert named == ["Forbidden file type: docs/My REPORT.PDF", "Forbidden file type: x.feather"]
    assert "[tool.jetstream.forbid-file-types] allow" in result.stderr


def test_forbid_file_types_scans_the_history(repo: Path, run: Run) -> None:
    """Each commit that added or changed a data file is named, a merge's own change included, until each has an exception; deleting the file isn't enough."""

    def commit(message: str) -> str:
        """Commit everything in ``repo`` and return the commit's SHA."""
        git(repo, "add", "--all")
        git(repo, "commit", "--quiet", "--message", message)
        return git(repo, "rev-parse", "HEAD").strip()

    def found() -> set[str]:
        """Return the lines the script names files in, checking its exit status agrees."""
        result: subprocess.CompletedProcess[str] = run(repo, "run-forbid-file-types.sh")
        lines: set[str] = {line for line in result.stderr.splitlines() if line.startswith("Forbidden file type")}
        assert result.returncode == (1 if lines else 0), result.stderr
        return lines

    (repo / "old é.csv").write_text("1\n")
    first: str = commit("root")
    main: str = git(repo, "symbolic-ref", "--short", "HEAD").strip()
    git(repo, "switch", "--quiet", "--create", "side")
    (repo / "side.csv").write_text("1\n")
    side: str = commit("side")
    git(repo, "switch", "--quiet", main)
    (repo / "old é.csv").write_text("2\n")
    changed: str = commit("change")
    git(repo, "merge", "--quiet", "--no-commit", "--no-ff", "side")
    (repo / "merge.csv").write_text("1\n")
    merge: str = commit("merge")
    for path in repo.glob("*.csv"):
        path.unlink()
    commit("delete them all")

    pairs: list[tuple[str, str]] = [(first, "old é.csv"), (side, "side.csv"), (changed, "old é.csv"), (merge, "merge.csv")]
    assert found() == {f"Forbidden file type in the history: commit {sha}: {path}" for sha, path in pairs}

    exceptions: str = "".join(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{sha}"\npath = "{path}"\nreason = "made up"\n' for sha, path in pairs)
    (repo / "pyproject.toml").write_text(exceptions)
    assert found() == set()


def test_forbid_file_types_passes_without_data_files(repo: Path, run: Run) -> None:
    """A repo with no data files, and no settings, passes."""
    add(repo, {"README.md": "# Title\n"})
    assert run(repo, "run-forbid-file-types.sh").returncode == 0


# --- mado


def test_mado_passes_good_markdown(repo: Path, run: Run) -> None:
    """Markdown that follows the mado.toml rules passes."""
    add(repo, {"README.md": "# Title\n\nSome text.\n"})
    assert run(repo, "run-mado.sh").returncode == 0


def test_mado_fails_bad_markdown(repo: Path, run: Run) -> None:
    """A heading with no space after the ``#`` fails MD018."""
    add(repo, {"README.md": "# Title\n\n#Not a heading\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-mado.sh")
    assert result.returncode != 0
    assert "MD018" in result.stdout + result.stderr


FRONT_MATTER: Final[str] = "---\ntitle: A page\n---\n\n"


def test_mado_passes_a_page_whose_title_is_in_its_front_matter(repo: Path, run: Run) -> None:
    """A page with a title in its front matter needs no top level heading (MD041, MD002), whatever its name."""
    add(repo, {"README.md": "# Title\n", "content/a [page].md": f"{FRONT_MATTER}Some text.\n\n## A heading\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-mado.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("files", "rule"),
    [
        ({"page.md": f"{FRONT_MATTER}#Not a heading\n"}, "page.md:5:1: MD018"),
        ({"page.md": f"{FRONT_MATTER}Some text.\n", "README.md": "No heading.\n"}, "README.md:1:1: MD041"),
        ({"page.md": "---\ndescription: No title\n---\n\nSome text.\n"}, "page.md:1:1: MD041"),
        ({"page.md": "---\ndescription: No title\n---\n\ntitle: in the text\n"}, "page.md:1:1: MD041"),
        ({"page.md": "---\n\ntitle: no front matter, as nothing ends it\n"}, "page.md:1:1: MD041"),
    ],
    ids=["other-rules", "other-files", "front-matter-without-a-title", "title-after-the-front-matter", "front-matter-that-doesn't-end"],
)
def test_mado_fails_what_a_title_in_front_matter_does_not_excuse(repo: Path, run: Run, files: dict[str, str], rule: str) -> None:
    """Front matter with a title only excuses its own file from MD041 and MD002."""
    add(repo, files)
    result: subprocess.CompletedProcess[str] = run(repo, "run-mado.sh")
    assert result.returncode == 1
    assert rule in result.stdout


def test_mado_still_skips_what_it_skipped(repo: Path, run: Run) -> None:
    """The files mado.toml excludes, hidden folders and gitignored files aren't checked, though mado is given each file by name."""
    add(repo, {"README.md": "# Title\n", "CHANGELOG.md": "No heading.\n", ".hidden/a.md": "No heading.\n", ".gitignore": "ignored.md\n"})
    (repo / "ignored.md").write_text("No heading.\n")
    result: subprocess.CompletedProcess[str] = run(repo, "run-mado.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_mado_checks_an_untracked_file(repo: Path, run: Run) -> None:
    """A Markdown file that isn't committed yet is checked."""
    (repo / "new.md").write_text("No heading.\n")
    assert "new.md:1:1: MD041" in run(repo, "run-mado.sh").stdout


# --- shellcheck


def test_shellcheck_fails_unquoted_variable(repo: Path, run: Run) -> None:
    """An unquoted variable fails, and shellcheck reports only the script that has one."""
    add(repo, {"a.sh": "#!/usr/bin/env bash\necho $1\n", "b.sh": '#!/usr/bin/env bash\necho "$1"\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-shellcheck.sh")
    assert result.returncode != 0
    assert "In a.sh line 2" in result.stdout
    assert "b.sh" not in result.stdout


def test_shellcheck_passes_with_no_shell_scripts(repo: Path, run: Run) -> None:
    """A repo with no *.sh files passes, rather than shellcheck failing with no arguments."""
    assert run(repo, "run-shellcheck.sh").returncode == 0


# --- shfmt

# A script in jetstream's style: 4-space indents, indented case items, a space after a redirect, and its padding (two spaces before a comment) as written.
SHFMT_GOOD: Final[str] = '#!/usr/bin/env bash\ncase "$1" in  # padded\n    a)\n        echo a > /dev/null\n        ;;\nesac\n'


def test_shfmt_passes_a_script_in_jetstreams_style(repo: Path, run: Run) -> None:
    """A script formatted in jetstream's style passes."""
    add(repo, {"a.sh": SHFMT_GOOD})
    result: subprocess.CompletedProcess[str] = run(repo, "run-shfmt.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("bad", "good"),
    [
        ("        echo a", "  echo a"),  # 2-space indent
        ("    a)", "a)"),  # case item not indented
        ("> /dev/null", ">/dev/null"),  # no space after the redirect
    ],
)
def test_shfmt_fails_and_shows_the_diff_then_write_fixes_it(repo: Path, run: Run, bad: str, good: str) -> None:
    """A script in another style fails with a diff naming only that script, and --write rewrites it to pass."""
    add(repo, {"a.sh": SHFMT_GOOD.replace(bad, good), "b.sh": SHFMT_GOOD})
    result: subprocess.CompletedProcess[str] = run(repo, "run-shfmt.sh")
    assert result.returncode != 0
    assert "--- a.sh.orig" in result.stdout
    assert "b.sh" not in result.stdout
    assert run(repo, "run-shfmt.sh", "--write").returncode == 0
    assert (repo / "a.sh").read_text() == SHFMT_GOOD


def test_shfmt_passes_with_no_shell_scripts(repo: Path, run: Run) -> None:
    """A repo with no *.sh files passes, rather than shfmt reading stdin."""
    assert run(repo, "run-shfmt.sh").returncode == 0


def test_shfmt_rejects_unknown_arguments(repo: Path, run: Run) -> None:
    """An argument other than --write is a usage error."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-shfmt.sh", "--fix")
    assert result.returncode == 1
    assert "usage: run-shfmt.sh [--write]" in result.stderr


# --- sqlfluff

# jetstream's sqlfluff keys, plus the dialect, which each repo sets.
SQLFLUFF_PYPROJECT: Final[str] = (CORE_PARTS / "pyproject.toml").read_text().replace("[tool.sqlfluff.core]\n", '[tool.sqlfluff.core]\ndialect = "sqlite"\n')


def test_sqlfluff_passes_good_sql_and_templates(repo: Path, run: Run) -> None:
    """Upper-case SQL passes, in a plain file and in a Jinja template."""
    add(
        repo,
        {
            "pyproject.toml": SQLFLUFF_PYPROJECT,
            "a.sql": "SELECT a FROM t\n",
            "b.sql.j2": "SELECT a FROM t\n{% if true %}WHERE a = 1{% endif %}\n",
        },
    )
    result: subprocess.CompletedProcess[str] = run(repo, "run-sqlfluff.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_sqlfluff_fails_with_jetstreams_rules(repo: Path, run: Run) -> None:
    """Lower-case keywords fail jetstream's capitalisation rule, and only that file is reported."""
    add(repo, {"pyproject.toml": SQLFLUFF_PYPROJECT, "a.sql": "select a from t\n", "b.sql": "SELECT a FROM t\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-sqlfluff.sh")
    assert result.returncode != 0
    assert "== [a.sql] FAIL" in result.stdout
    assert "CP01" in result.stdout  # jetstream's upper-case keywords
    assert "b.sql" not in result.stdout


def test_sqlfluff_passes_with_no_sql(repo: Path, run: Run) -> None:
    """A repo with no SQL files passes."""
    assert run(repo, "run-sqlfluff.sh").returncode == 0


# --- ruff and ty


# jetstream's ruff keys, as the python pack writes them into a repo's pyproject.toml.
PYTHON_PYPROJECT: Final[str] = (PYTHON_PARTS / "pyproject.toml").read_text()
GOOD_PYTHON: Final[str] = '"""A module."""\n\nANSWER: int = 42\n'


def test_ruff_passes_good_python(repo: Path, run: Run) -> None:
    """A module that meets every rule jetstream selects passes."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": GOOD_PYTHON})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ruff.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_fails_a_lint_finding(repo: Path, run: Run) -> None:
    """An unused import fails ruff check."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": '"""A module."""\n\nimport os\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ruff.sh")
    assert result.returncode != 0
    assert "F401" in result.stdout


def test_ruff_fails_unformatted_python_without_changing_it(repo: Path, run: Run) -> None:
    """Unformatted code fails ruff format's check, and the file is left as it was."""
    unformatted: str = GOOD_PYTHON.replace("ANSWER: int = 42", "ANSWER: int=42")
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": unformatted})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ruff.sh")
    assert result.returncode != 0
    assert "1 file would be reformatted" in result.stdout
    assert (repo / "a.py").read_text() == unformatted


def test_ruff_skips_the_repos_excludes(repo: Path, run: Run) -> None:
    """A file in the repo's [tool.ruff] exclude isn't checked, though the script names it."""
    pyproject: str = PYTHON_PYPROJECT.replace("[tool.ruff]\n", '[tool.ruff]\nexclude = ["generated"]\n')
    add(repo, {"pyproject.toml": pyproject, "a.py": GOOD_PYTHON, "generated/b.py": "import os\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ruff.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_ruff_passes_with_no_python(repo: Path, run: Run) -> None:
    """A repo with no *.py files passes."""
    assert run(repo, "run-ruff.sh").returncode == 0


def test_ty_passes_good_python(repo: Path, run: Run) -> None:
    """Correctly typed code passes."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": GOOD_PYTHON})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ty.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_ty_fails_a_type_error(repo: Path, run: Run) -> None:
    """Assigning a str to a variable annotated int fails."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": GOOD_PYTHON.replace("42", '"42"')})
    result: subprocess.CompletedProcess[str] = run(repo, "run-ty.sh")
    assert result.returncode != 0
    assert "invalid-assignment" in result.stdout


def test_ty_passes_with_no_python(repo: Path, run: Run) -> None:
    """A repo with no *.py files passes."""
    assert run(repo, "run-ty.sh").returncode == 0


# --- bandit, deptry and pyscn


# A call bandit flags (B310), and ruff doesn't: the URL is https.
URLOPEN_PYTHON: Final[str] = '"""A module."""\n\nimport urllib.request\n\nurllib.request.urlopen("https://example.com")\n'


def test_bandit_passes_good_python(repo: Path, run: Run) -> None:
    """A module with no security findings passes, and an assert is allowed."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": GOOD_PYTHON + "\nassert ANSWER\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-bandit.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_bandit_fails_a_finding(repo: Path, run: Run) -> None:
    """A call to urlopen fails bandit's B310."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "a.py": URLOPEN_PYTHON})
    result: subprocess.CompletedProcess[str] = run(repo, "run-bandit.sh")
    assert result.returncode != 0
    assert "B310" in result.stdout


def test_bandit_skips_tests(repo: Path, run: Run) -> None:
    """A finding under tests/ isn't reported: ruff's S rules check the tests."""
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT, "tests/test_a.py": URLOPEN_PYTHON})
    result: subprocess.CompletedProcess[str] = run(repo, "run-bandit.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_bandit_passes_with_no_python(repo: Path, run: Run) -> None:
    """A repo with no *.py files passes."""
    assert run(repo, "run-bandit.sh").returncode == 0


# A project with no dependencies, as deptry reads it.
DEPTRY_PYPROJECT: Final[str] = '[project]\nname = "a"\nversion = "0"\ndependencies = []\n'


def test_deptry_passes_declared_imports(repo: Path, run: Run) -> None:
    """A module importing only the standard library passes."""
    add(repo, {"pyproject.toml": DEPTRY_PYPROJECT, "a.py": '"""A module."""\n\nimport os\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-deptry.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_deptry_fails_an_undeclared_import(repo: Path, run: Run) -> None:
    """Importing a package the project doesn't declare fails DEP001."""
    add(repo, {"pyproject.toml": DEPTRY_PYPROJECT, "a.py": '"""A module."""\n\nimport not_a_dependency\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-deptry.sh")
    assert result.returncode != 0
    assert "DEP001" in result.stderr


def test_pyscn_passes_good_python(repo: Path, run: Run) -> None:
    """Simple code scores above the floor, and only the score is printed."""
    add(repo, {"a.py": GOOD_PYTHON})
    result: subprocess.CompletedProcess[str] = run(repo, "run-pyscn.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.fullmatch(r"pyscn: health score \d+ \(A\)\n", result.stdout)
    assert result.stderr == ""


def test_pyscn_fails_below_the_floor(repo: Path, run: Run) -> None:
    """Four copies of a 30-branch function score below 90."""
    body: str = "".join(f"    if x == {i}:\n        y = x + {i}\n        return y * 2\n" for i in range(30))
    functions: str = "".join(f'\n\ndef f{n}(x: int) -> int:\n    """Return something."""\n{body}    return 0\n' for n in range(4))
    add(repo, {"a.py": '"""A module."""\n' + functions})
    result: subprocess.CompletedProcess[str] = run(repo, "run-pyscn.sh")
    assert result.returncode != 0
    assert "is below 90" in result.stderr


def test_pyscn_passes_with_no_python(repo: Path, run: Run) -> None:
    """A repo with no *.py files passes."""
    assert run(repo, "run-pyscn.sh").returncode == 0


# --- zizmor


def test_zizmor_passes_with_no_workflows(repo: Path, run: Run) -> None:
    """A repo with no workflows passes."""
    assert run(repo, "run-zizmor.sh").returncode == 0


def test_zizmor_fails_an_unpinned_action(repo: Path, run: Run) -> None:
    """An action pinned to a tag, not a commit SHA, fails."""
    add(
        repo,
        {
            ".github/workflows/ci.yaml": ("---\nname: ci\non: push\npermissions: {}\njobs:\n  test:\n    runs-on: ubuntu-latest\n    steps:\n      - uses: actions/checkout@v5\n"),
        },
    )
    result: subprocess.CompletedProcess[str] = run(repo, "run-zizmor.sh")
    assert result.returncode != 0
    assert "unpinned" in result.stdout


def test_zizmor_rejects_an_unknown_persona(repo: Path, run: Run) -> None:
    """An argument zizmor rejects fails the script."""
    assert run(repo, "run-zizmor.sh", "--persona", "nope").returncode == 1


# --- gitleaks


def test_gitleaks_passes_a_clean_history(repo: Path, run: Run) -> None:
    """A history with no secrets passes."""
    add(repo, {"a.txt": "nothing secret\n"})
    git(repo, "commit", "--quiet", "-m", "clean")
    assert run(repo, "run-gitleaks.sh").returncode == 0


def test_gitleaks_finds_a_committed_secret(repo: Path, run: Run) -> None:
    """A GitHub token in a commit fails."""
    add(repo, {"config.txt": 'github_token = "ghp_' + "Z3x9Qm2LkP7vR4tY8wN1bC6dF0hJ5sA2eG7u" + '"\n'})
    git(repo, "commit", "--quiet", "-m", "oops")
    result: subprocess.CompletedProcess[str] = run(repo, "run-gitleaks.sh")
    assert result.returncode != 0
    assert "leaks found" in result.stdout + result.stderr


def test_gitleaks_finds_a_staged_secret(repo: Path, run: Run) -> None:
    """A GitHub token that's staged, but not committed yet, fails, naming its file and line but not the token."""
    token: str = "ghp_" + "Z3x9Qm2LkP7vR4tY8wN1bC6dF0hJ5sA2eG7u"
    git(repo, "commit", "--quiet", "-m", "clean")
    add(repo, {"config.txt": f'github_token = "{token}"\n'})
    result: subprocess.CompletedProcess[str] = run(repo, "run-gitleaks.sh")
    output: str = result.stdout + result.stderr
    assert result.returncode != 0
    assert "leaks found" in output
    assert "config.txt:github-pat:1" in output
    assert token not in output


# --- trivy


@pytest.mark.integration  # downloads trivy's vulnerability database
def test_trivy_reads_jetstreams_and_the_repos_exceptions(repo: Path, run: Run) -> None:
    """A finding is ignored when either .jetstream/trivyignore or .trivyignore lists it, until the exception expires."""
    add(repo, {"requirements.txt": "requests==2.31.0\n"})  # has known MEDIUM advisories
    found: subprocess.CompletedProcess[str] = run(repo, "run-trivy.sh")
    assert found.returncode != 0
    ids: list[str] = sorted(set(re.findall(r"CVE-\d{4}-\d+", found.stdout)))
    assert ids, found.stdout
    exceptions: str = "".join(f"{vuln_id} exp:2099-01-01\n" for vuln_id in ids)

    (repo / ".jetstream").mkdir()
    (repo / ".jetstream" / "trivyignore").write_text(exceptions)
    assert run(repo, "run-trivy.sh").returncode == 0

    (repo / ".jetstream" / "trivyignore").unlink()
    (repo / ".trivyignore").write_text(exceptions)
    assert run(repo, "run-trivy.sh").returncode == 0

    (repo / ".trivyignore").write_text("".join(f"{vuln_id} exp:2000-01-01\n" for vuln_id in ids))  # expired
    assert run(repo, "run-trivy.sh").returncode != 0


def test_trivy_config_includes_dev_dependencies(repo: Path, tmp_path: Path) -> None:
    """The core .trivy.yaml makes trivy see a lockfile's dev dependencies, which it otherwise leaves out (a CycloneDX SBOM lists what it sees, offline)."""
    lockfile: dict[str, Any] = {
        "name": "site",
        "lockfileVersion": 3,
        "requires": True,
        "packages": {
            "": {"name": "site", "devDependencies": {"left-pad": "1.3.0"}},
            "node_modules/left-pad": {"version": "1.3.0", "resolved": "https://registry.npmjs.org/left-pad/-/left-pad-1.3.0.tgz", "dev": True},
        },
    }
    add(repo, {"package-lock.json": json.dumps(lockfile)})
    result: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603 (only the test's own arguments)
        [str(VENV_BIN / "trivy"), "fs", "--quiet", "--config", ".trivy.yaml", "--format", "cyclonedx", "--cache-dir", str(tmp_path / "cache"), "."],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )
    names: list[str] = [component["name"] for component in json.loads(result.stdout).get("components", [])]
    assert "left-pad" in names


# --- pip-audit and python licenses


def lock(repo: Path, *dependencies: str) -> None:
    """Give ``repo`` a project depending on ``dependencies``, with its uv.lock, and stage them."""
    listed: str = ", ".join(f'"{dependency}"' for dependency in dependencies)
    add(repo, {"pyproject.toml": PYTHON_PYPROJECT + f'\n[project]\nname = "a"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\ndependencies = [{listed}]\n'})
    uv: str | None = shutil.which("uv")
    assert uv is not None
    subprocess.run([uv, "lock", "--quiet"], cwd=repo, check=True)  # noqa: S603 (only the tests' own arguments)
    git(repo, "add", "uv.lock")


@pytest.mark.integration  # locks from PyPI, and looks up advisories
def test_pip_audit_reads_jetstreams_and_the_repos_exceptions(repo: Path, run: Run) -> None:
    """A finding is ignored when either .jetstream/pip-audit-ignore or .pip-audit-ignore lists it, until the exception expires."""
    lock(repo, "jinja2==3.1.4")  # has known advisories
    found: subprocess.CompletedProcess[str] = run(repo, "run-pip-audit.sh")
    assert found.returncode != 0
    ids: list[str] = sorted(set(re.findall(r"\b(?:PYSEC|GHSA)-[\w-]+", found.stdout)))
    assert ids, found.stdout + found.stderr
    exceptions: str = "".join(f"{vuln_id} exp:2099-01-01  # why\n" for vuln_id in ids)

    (repo / ".jetstream").mkdir()
    (repo / ".jetstream" / "pip-audit-ignore").write_text(exceptions)
    result: subprocess.CompletedProcess[str] = run(repo, "run-pip-audit.sh")
    assert result.returncode == 0, result.stdout + result.stderr

    (repo / ".jetstream" / "pip-audit-ignore").unlink()
    (repo / ".pip-audit-ignore").write_text(exceptions)
    assert run(repo, "run-pip-audit.sh").returncode == 0

    (repo / ".pip-audit-ignore").write_text("".join(f"{vuln_id} exp:2000-01-01\n" for vuln_id in ids))  # expired
    assert run(repo, "run-pip-audit.sh").returncode != 0


def lock_local(repo: Path, *dependencies: str) -> None:
    """Lock ``repo`` with ``dependencies``, and with packages from git, a folder and an editable folder; the last needs jinja2 3.1.4."""
    other: Path = repo.parent / "from-git"
    for folder, name, needs in ((other, "from-git", ""), (repo / "libs" / "local", "local", ""), (repo / "libs" / "editable", "editable", '"jinja2==3.1.4"')):
        folder.mkdir(parents=True)
        (folder / "pyproject.toml").write_text(f'[project]\nname = "{name}"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\ndependencies = [{needs}]\n\n[build-system]\nrequires = ["hatchling"]\n')
    git(other, "init", "--quiet")
    git(other, "add", ".")
    git(other, "-c", "user.name=A", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false", "commit", "--quiet", "-m", "x")
    pyproject: Path = repo / "pyproject.toml"
    listed: str = ", ".join(f'"{dependency}"' for dependency in ("from-git", "local", "editable", *dependencies))
    sources: str = f'from-git = {{git = "{other.as_uri()}"}}\nlocal = {{path = "libs/local"}}\neditable = {{path = "libs/editable", editable = true}}\n'
    pyproject.write_text(PYTHON_PYPROJECT + f'\n[project]\nname = "a"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\ndependencies = [{listed}]\n\n[tool.uv.sources]\n{sources}')
    uv: str | None = shutil.which("uv")
    assert uv is not None
    subprocess.run([uv, "lock", "--quiet"], cwd=repo, check=True)  # noqa: S603 (only the tests' own arguments)
    git(repo, "add", ".")


@pytest.mark.integration  # locks from PyPI, and looks up advisories
def test_pip_audit_leaves_out_packages_from_git_and_folders_but_not_what_they_need(repo: Path, run: Run) -> None:
    """A package that isn't from an index is named, not audited, and its own dependencies still are."""
    lock_local(repo)
    result: subprocess.CompletedProcess[str] = run(repo, "run-pip-audit.sh")
    assert "does not contain a hash" not in result.stderr
    for name in ("from-git @ git+file:", "./libs/local", "-e ./libs/editable"):
        assert f"pip-audit: not from a package index, so not audited: {name}" in result.stderr
    assert result.returncode == 1
    assert "jinja2 3.1.4" in re.sub(" +", " ", result.stdout)


@pytest.mark.integration  # locks from PyPI, and looks up advisories
def test_prune_pip_audit_ignore_works_with_packages_from_git_and_folders(repo: Path, run: Run) -> None:
    """The audit behind the prune leaves out the same packages."""
    lock_local(repo)
    add(repo, {".pip-audit-ignore": "CVE-2024-56326 exp:2099-01-01  # why\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-pip-audit-ignore.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "prune: .pip-audit-ignore: CVE-2024-56326: still needed" in result.stdout


def test_pip_audit_fails_a_malformed_exception(repo: Path, run: Run) -> None:
    """An exception with something other than exp:YYYY-MM-DD after its ID fails, naming the file."""
    add(repo, {".pip-audit-ignore": "PYSEC-2026-1 2026-12-01\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-pip-audit.sh")
    assert result.returncode != 0
    assert ".pip-audit-ignore: 'PYSEC-2026-1 2026-12-01': expected exp:YYYY-MM-DD" in result.stderr


# run-python-licenses.sh reads licenses from the packages installed next to
# it, which in these tests is jetstream's own .venv, so each test depends on
# packages jetstream installs, at the versions it installs.


def test_python_licenses_passes_a_project_with_no_dependencies(repo: Path, run: Run) -> None:
    """A project with no product dependencies yet, such as a new repo, has no licenses to check, so it passes."""
    lock(repo)
    result: subprocess.CompletedProcess[str] = run(repo, "run-python-licenses.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.integration  # locks from PyPI
def test_python_licenses_leaves_out_every_default_group(repo: Path, run: Run) -> None:
    """A dependency group is for development, so one that uv installs by default besides dev isn't checked either."""
    lock(repo)
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text() + '\n[dependency-groups]\ndev = []\nlint = ["yamllint==1.38.0"]\n\n[tool.uv]\ndefault-groups = ["dev", "lint"]\n')  # yamllint is GPL
    uv: str | None = shutil.which("uv")
    assert uv is not None
    subprocess.run([uv, "lock", "--quiet"], cwd=repo, check=True)  # noqa: S603 (only the tests' own arguments)
    result: subprocess.CompletedProcess[str] = run(repo, "run-python-licenses.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_python_licenses_leaves_out_workspace_members(repo: Path, run: Run) -> None:
    """A member of the repo's own uv workspace is the repo's code, so it isn't checked as a dependency."""
    (repo / "packages" / "member").mkdir(parents=True)
    (repo / "packages" / "member" / "pyproject.toml").write_text(f'[project]\nname = "member"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\n\n[build-system]\nrequires = ["hatchling"]\n')
    pyproject: str = f'[project]\nname = "a"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\ndependencies = ["member"]\n\n[tool.uv.workspace]\nmembers = ["packages/*"]\n\n[tool.uv.sources]\nmember = {{workspace = true}}\n'
    add(repo, {"pyproject.toml": pyproject})
    uv: str | None = shutil.which("uv")
    assert uv is not None
    subprocess.run([uv, "lock", "--quiet"], cwd=repo, check=True)  # noqa: S603 (only the tests' own arguments)
    result: subprocess.CompletedProcess[str] = run(repo, "run-python-licenses.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.integration  # locks from PyPI
def test_python_licenses_passes_allowed_and_reviewed_licenses(repo: Path, run: Run) -> None:
    """An MIT dependency passes, as does Jinja2, whose metadata only says BSD but whose license python-licenses.toml records."""
    lock(repo, "tomlkit==0.15.2", "jinja2==3.1.6")
    result: subprocess.CompletedProcess[str] = run(repo, "run-python-licenses.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.integration  # locks from PyPI
def test_python_licenses_fails_a_license_jetstream_doesnt_allow(repo: Path, run: Run) -> None:
    """A GPL dependency fails, naming the package and its license."""
    lock(repo, "yamllint==1.38.0")
    result: subprocess.CompletedProcess[str] = run(repo, "run-python-licenses.sh")
    assert result.returncode == 1
    assert re.search(r"^yamllint \S+: GPL-3.0-or-later isn't allowed in a direct product dependency$", result.stdout, re.MULTILINE), result.stdout
    assert "aren't allowed in a product dependency, or need a review" in result.stderr


# --- prune constraints and exclude-newer-package

# The prune scripts' exit status when they couldn't check the entries.
PRUNE_ERROR: Final[int] = 2


def lock_project(repo: Path, uv_table: str) -> None:
    """Give ``repo`` a project depending on flask 3.0.0 (which needs Jinja2>=3.1.2), with ``uv_table`` and its uv.lock."""
    add(repo, {"pyproject.toml": f'[project]\nname = "a"\nversion = "0"\nrequires-python = "{THIS_PYTHON}"\ndependencies = ["flask==3.0.0"]\n\n[tool.uv]\n{uv_table}'})
    uv: str | None = shutil.which("uv")
    assert uv is not None
    subprocess.run([uv, "lock", "--quiet"], cwd=repo, check=True)  # noqa: S603 (only the tests' own arguments)
    git(repo, "add", "uv.lock")


@pytest.mark.parametrize("script", ["run-prune-constraints.sh", "run-prune-exclude-newer-package.sh"])
def test_prune_passes_with_nothing_to_check(repo: Path, run: Run, script: str) -> None:
    """A repo with no entries passes without locking anything."""
    add(repo, {"pyproject.toml": '[project]\nname = "a"\n'})
    result: subprocess.CompletedProcess[str] = run(repo, script)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "prune: no [tool.uv]" in result.stdout


@pytest.mark.integration  # locks from PyPI
def test_prune_constraints_names_only_the_redundant_one(repo: Path, run: Run) -> None:
    """A floor flask already requires is redundant; a higher one is still needed; the repo's files don't change."""
    lock_project(repo, 'constraint-dependencies = [\n    "jinja2>=3.1.6",  # CVE-2025-27516\n    "Jinja2>=3.1.2",\n]\n')
    before: str = (repo / "pyproject.toml").read_text() + (repo / "uv.lock").read_text()
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-constraints.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "prune: jinja2>=3.1.6: still needed" in result.stdout
    assert "prune: Jinja2>=3.1.2: redundant" in result.stdout
    assert (repo / "pyproject.toml").read_text() + (repo / "uv.lock").read_text() == before


@pytest.mark.integration  # locks from PyPI
def test_prune_constraints_names_one_for_a_package_nothing_needs(repo: Path, run: Run) -> None:
    """A floor for a package that's no longer in uv.lock is redundant, though the project locks with its inverse."""
    lock_project(repo, 'constraint-dependencies = [\n    "Tomli_W>=1.1.0",\n    "jinja2>=3.1.6",\n]\n')
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-constraints.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "prune: Tomli_W>=1.1.0: redundant, so remove it (uv.lock has no Tomli_W)" in result.stdout
    assert "prune: jinja2>=3.1.6: still needed" in result.stdout


@pytest.mark.integration  # locks from PyPI
def test_prune_exclude_newer_package_names_an_override_that_changes_nothing(repo: Path, run: Run) -> None:
    """An override for a package locked at an old release is redundant."""
    lock_project(repo, 'exclude-newer = "7 days"\nexclude-newer-package = { flask = "2026-11-19T00:00:00Z" }\n')
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-exclude-newer-package.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "prune: flask: redundant, so remove it (3.0.0 locks without it)" in result.stdout


@pytest.mark.integration  # locks from PyPI
def test_prune_stops_when_the_lock_is_out_of_date(repo: Path, run: Run) -> None:
    """A uv.lock that doesn't match pyproject.toml is an error, not a list of redundant entries."""
    lock_project(repo, 'constraint-dependencies = ["jinja2>=3.1.6"]\n')
    (repo / "pyproject.toml").write_text((repo / "pyproject.toml").read_text().replace("flask==3.0.0", "flask==3.0.1"))
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-constraints.sh")
    assert result.returncode == PRUNE_ERROR, result.stdout + result.stderr
    assert "doesn't lock as it is, so nothing was checked" in result.stderr


# --- prune trivyignore and pip-audit-ignore


@pytest.mark.parametrize(("script", "exceptions"), [("run-prune-trivyignore.sh", ".trivyignore"), ("run-prune-pip-audit-ignore.sh", ".pip-audit-ignore")])
def test_prune_exceptions_passes_with_nothing_to_check(repo: Path, run: Run, script: str, exceptions: str) -> None:
    """Without an unexpired exception there's nothing to scan for, so the script passes without scanning."""
    add(repo, {"pyproject.toml": '[project]\nname = "a"\n', exceptions: "# a comment\nCVE-2000-0001 exp:2000-01-01  # expired\n"})
    result: subprocess.CompletedProcess[str] = run(repo, script)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "exceptions to check" in result.stdout


@pytest.mark.integration  # downloads trivy's vulnerability database
def test_prune_trivyignore_names_only_the_redundant_exceptions(repo: Path, run: Run) -> None:
    """An exception matching a finding's CVE or GHSA ID is still needed; one matching nothing is redundant; an expired one isn't checked."""
    add(repo, {"requirements.txt": "requests==2.31.0\n"})  # has known MEDIUM advisories, among them CVE-2024-35195 (GHSA-9wx4-h78v-vm56)
    add(repo, {".trivyignore": "CVE-2024-35195 exp:2099-01-01  # why\nGHSA-9wx4-h78v-vm56 exp:2099-01-01\nCVE-2000-0001 exp:2099-01-01\nCVE-2000-0002 exp:2000-01-01\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-trivyignore.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "prune: .trivyignore: CVE-2024-35195: still needed" in result.stdout
    assert "prune: .trivyignore: GHSA-9wx4-h78v-vm56: still needed" in result.stdout
    assert "prune: .trivyignore: CVE-2000-0001: redundant" in result.stdout
    assert "CVE-2000-0002" not in result.stdout


@pytest.mark.integration  # locks from PyPI, and looks up advisories
def test_prune_pip_audit_ignore_names_only_the_redundant_exceptions(repo: Path, run: Run) -> None:
    """An exception matching a finding's ID or alias is still needed; one matching nothing is redundant."""
    lock(repo, "jinja2==3.1.4")  # has known advisories, among them PYSEC-2026-1475 (CVE-2024-56326)
    add(repo, {".pip-audit-ignore": "CVE-2024-56326 exp:2099-01-01  # why\nPYSEC-2000-1 exp:2099-01-01\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-prune-pip-audit-ignore.sh")
    assert result.returncode == 1, result.stdout + result.stderr
    assert "prune: .pip-audit-ignore: CVE-2024-56326: still needed" in result.stdout
    assert "prune: .pip-audit-ignore: PYSEC-2000-1: redundant" in result.stdout


# --- sync-dependabot-alerts


def fake_gh(tmp_path: Path, alerts: list[dict[str, object]]) -> tuple[Path, Path]:
    """Return a folder holding a fake gh, which lists ``alerts`` and logs every call, and its log."""
    folder: Path = tmp_path / "fake-gh"
    folder.mkdir()
    log: Path = tmp_path / "gh.log"
    log.touch()
    (tmp_path / "alerts.json").write_text(json.dumps(alerts))
    gh: Path = folder / "gh"
    gh.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\nif [[ "$2" == --paginate ]]; then cat "{tmp_path / "alerts.json"}"; fi\n')
    gh.chmod(0o755)
    return folder, log


def dependabot_alert(number: int, cve: str, dismissed_comment: str | None = None) -> dict[str, object]:
    """Return a Dependabot alert for ``cve``, dismissed with ``dismissed_comment`` if it's given."""
    return {
        "number": number,
        "state": "open" if dismissed_comment is None else "dismissed",
        "dismissed_comment": dismissed_comment,
        "dismissed_reason": None if dismissed_comment is None else "tolerable_risk",
        "security_advisory": {"ghsa_id": f"GHSA-{number}", "identifiers": [{"type": "CVE", "value": cve}]},
    }


def test_sync_dependabot_alerts_applies_each_change(repo: Path, system_path: str, tmp_path: Path) -> None:
    """An accepted alert is dismissed, the sync's own dismissal with no exception is reopened, and anyone else's is left alone."""
    gh_folder: Path
    log: Path
    gh_folder, log = fake_gh(
        tmp_path,
        [
            dependabot_alert(1, "CVE-2099-1"),
            dependabot_alert(2, "CVE-2099-2", dismissed_comment="[jetstream exceptions] gone"),
            dependabot_alert(3, "CVE-2099-3", dismissed_comment="by hand"),
        ],
    )
    add(repo, {".trivyignore": "CVE-2099-1  # why\nCVE-2099-3\n"})
    result: subprocess.CompletedProcess[str] = run_script(f"{gh_folder}:{system_path}", repo, "run-sync-dependabot-alerts.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert log.read_text().splitlines() == [
        "api --paginate repos/{owner}/{repo}/dependabot/alerts?state=open,dismissed&per_page=100",
        "api --silent -X PATCH repos/{owner}/{repo}/dependabot/alerts/1 -f state=dismissed -f dismissed_reason=tolerable_risk -f dismissed_comment=[jetstream exceptions] .trivyignore (exp none): why",
        "api --silent -X PATCH repos/{owner}/{repo}/dependabot/alerts/2 -f state=open",
    ]
    assert "sync: #3 GHSA-3: dismissed (tolerable_risk) by someone other than the sync, so left alone" in result.stderr


def test_sync_dependabot_alerts_changes_nothing_when_they_match(repo: Path, system_path: str, tmp_path: Path) -> None:
    """With nothing to change, only the alerts are fetched."""
    gh_folder: Path
    log: Path
    gh_folder, log = fake_gh(tmp_path, [dependabot_alert(1, "CVE-2099-1")])
    result: subprocess.CompletedProcess[str] = run_script(f"{gh_folder}:{system_path}", repo, "run-sync-dependabot-alerts.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "sync: the Dependabot alerts already match the exceptions" in result.stdout
    assert len(log.read_text().splitlines()) == 1


# --- update-jetstream


def fake_gh_answering(tmp_path: Path, answers: dict[str, str]) -> tuple[Path, Path]:
    """Return a folder holding a fake gh, which logs every call and prints the answer for the first part of ``answers`` its arguments contain, and its log."""
    folder: Path = tmp_path / "fake-gh"
    folder.mkdir()
    log: Path = tmp_path / "gh.log"
    log.touch()
    cases: str = "".join(f'    *"{part}"*) printf "%s\\n" "{answer}" ;;\n' for part, answer in answers.items())
    gh: Path = folder / "gh"
    gh.write_text(f'#!/usr/bin/env bash\necho "$*" >> "{log}"\ncase "$*" in\n{cases}esac\n')
    gh.chmod(0o755)
    return folder, log


def jetstream_releases(tmp_path: Path, *tags: str) -> Path:
    """Return a git repo standing in for jetstream's, with ``tags``."""
    releases: Path = tmp_path / "jetstream"
    releases.mkdir()
    git(releases, "init", "--quiet")
    git(releases, "-c", "user.name=R", "-c", "user.email=r@example.com", "-c", "commit.gpgsign=false", "commit", "--quiet", "--allow-empty", "-m", "release")
    for tag in tags:
        git(releases, "tag", tag)
    return releases


def pin_jetstream(repo: Path, releases: Path, tag: str) -> None:
    """Pin ``repo``'s jetstream to ``tag`` of ``releases``, and commit it."""
    add(repo, {"pyproject.toml": f'[tool.uv.sources]\ncloudfeaster-jetstream = {{ git = "{releases}", tag = "{tag}" }}\n'})
    git(repo, "commit", "--quiet", "-m", "pin")


def test_update_jetstream_does_nothing_without_a_release_pin(repo: Path, system_path: str, tmp_path: Path) -> None:
    """A repo with no tag pin, such as jetstream itself, has nothing to update, and gh isn't called."""
    gh_folder: Path
    log: Path
    gh_folder, log = fake_gh_answering(tmp_path, {})
    add(repo, {"pyproject.toml": "[project]\nname = 'x'\n"})
    result: subprocess.CompletedProcess[str] = run_script(f"{gh_folder}:{system_path}", repo, "run-update-jetstream.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "nothing to update" in result.stdout
    assert not log.read_text()


def test_update_jetstream_closes_its_pull_request_once_the_pin_is_up_to_date(repo: Path, system_path: str, tmp_path: Path) -> None:
    """With the latest release pinned, an open update pull request is closed, with a comment."""
    pin_jetstream(repo, jetstream_releases(tmp_path, "v0.1.0", "v0.2.0"), "v0.2.0")
    gh_folder: Path
    log: Path
    gh_folder, log = fake_gh_answering(tmp_path, {"pulls?state=open": "7\tbuild(deps): update jetstream from v0.1.0 to v0.2.0"})
    result: subprocess.CompletedProcess[str] = run_script(f"{gh_folder}:{system_path}", repo, "run-update-jetstream.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "update: closing #7" in result.stdout
    calls: list[str] = log.read_text().splitlines()
    assert calls[1].startswith("api --silent -X POST repos/{owner}/{repo}/issues/7/comments")
    assert calls[2] == "api --silent -X PATCH repos/{owner}/{repo}/pulls/7 -f state=closed"


def test_update_jetstream_leaves_a_pull_request_that_is_already_up_to_date(repo: Path, system_path: str, tmp_path: Path) -> None:
    """An open pull request for the latest release, on the commit checked out, is left as it is."""
    pin_jetstream(repo, jetstream_releases(tmp_path, "v0.1.0", "v0.10.0", "v0.9.0"), "v0.1.0")
    head: str = git(repo, "rev-parse", "HEAD").strip()
    gh_folder: Path
    log: Path
    gh_folder, log = fake_gh_answering(
        tmp_path,
        {"pulls?state=open": "7\tbuild(deps): update jetstream from v0.1.0 to v0.10.0", "commits/jetstream/update": head},
    )
    result: subprocess.CompletedProcess[str] = run_script(f"{gh_folder}:{system_path}", repo, "run-update-jetstream.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "update: #7 already updates jetstream to v0.10.0" in result.stdout
    assert log.read_text().splitlines() == [
        'api repos/{owner}/{repo}/pulls?state=open&head={owner}:jetstream/update --jq .[] | "\\(.number)\\t\\(.title)"',
        "api repos/{owner}/{repo}/commits/jetstream/update --jq .parents[0].sha",
    ]
    assert not git(repo, "status", "--porcelain")


# --- Node tools (website pack)

NODE: Final[Path] = ROOT / "src" / "jetstream" / "node"


@pytest.fixture
def node_tool(tmp_path: Path) -> Iterator[Callable[[str], Path]]:
    """Return a function that gives where a Node tool is installed, with the folder moved out of the way, until the test ends."""
    moved: list[tuple[Path, Path]] = []

    def folder(tool: str) -> Path:
        tools: Path = VENV_BIN.parent / f"jetstream-{tool}"
        saved: Path = tmp_path / f"saved-{tool}"
        if tools.exists():
            tools.rename(saved)
        moved.append((tools, saved))
        return tools

    yield folder
    for tools, saved in moved:
        shutil.rmtree(tools, ignore_errors=True)
        if saved.exists():
            saved.rename(tools)


def install_fake_tool(tools: Path, tool: str, command: str) -> None:
    """Put a finished install of ``tool`` in ``tools``, whose ``command`` only says it ran."""
    executable: Path = tools / "node_modules" / ".bin" / command
    executable.parent.mkdir(parents=True)
    executable.write_text(f'#!/bin/bash\necho "fake {command} $* NODE_ENV=${{NODE_ENV:-}}"\n')
    executable.chmod(0o755)
    shutil.copy(NODE / tool / "package-lock.json", tools / "installed.json")


@pytest.mark.parametrize(("tool", "command"), [("astro-check", "astro-check"), ("lighthouse", "lhci")])
@pytest.mark.parametrize("left", ["nothing", "copied-lockfile", "another-lockfile", "installed-json-without-the-command"])
def test_a_node_tool_is_installed_unless_its_install_is_complete(repo: Path, system_path: str, tmp_path: Path, node_tool: Callable[[str], Path], tool: str, command: str, left: str) -> None:
    """A tool that isn't there, whose install npm ci didn't finish, that another release's lockfile installed, or whose command has gone, is installed again."""
    tools: Path = node_tool(tool)
    if left != "nothing":
        install_fake_tool(tools, tool, command)
    if left == "copied-lockfile":  # as npm ci leaves it when it fails part way
        (tools / "installed.json").rename(tools / "package-lock.json")
    elif left == "another-lockfile":
        (tools / "installed.json").write_text("{}\n")
    elif left == "installed-json-without-the-command":
        (tools / "node_modules" / ".bin" / command).unlink()
    bin_dir: Path = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "npm").write_text('#!/bin/bash\necho "fake npm $*"; exit 1\n')  # npm ci, attempted, then failing offline
    (bin_dir / "npm").chmod(0o755)
    result: subprocess.CompletedProcess[str] = run_script(f"{bin_dir}:{system_path}", repo, "run-install-node-tool.sh", tool, command)
    assert "fake npm ci" in result.stderr
    assert not result.stdout
    assert result.returncode == 1
    assert not (tools / "installed.json").exists()
    assert (tools / "package.json").read_bytes() == (NODE / tool / "package.json").read_bytes()


def test_a_complete_node_tool_isnt_installed_again(repo: Path, run: Run, node_tool: Callable[[str], Path]) -> None:
    """A tool whose install finished, from this release's lockfile, is used as it is: npm, which isn't on PATH, isn't run."""
    tools: Path = node_tool("astro-check")
    install_fake_tool(tools, "astro-check", "astro-check")
    result: subprocess.CompletedProcess[str] = run(repo, "run-install-node-tool.sh", "astro-check", "astro-check")
    assert result.returncode == 0, result.stderr
    assert result.stdout == f"{tools}\n"


def test_install_node_tool_needs_its_arguments(repo: Path, run: Run) -> None:
    """The script takes a tool and its command."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-install-node-tool.sh", "lighthouse")
    assert result.returncode == 1
    assert "usage: run-install-node-tool.sh <tool> <command>" in result.stderr


@pytest.fixture
def no_node_path(system_path: str, tmp_path: Path) -> str:
    """Return the PATH the scripts are tested with, without Node (and npm isn't on it either)."""
    bin_dir: Path = tmp_path / "no-node"
    bin_dir.mkdir()
    for command in Path(system_path).iterdir():
        if command.name != "node":
            (bin_dir / command.name).symlink_to(command.resolve())
    return str(bin_dir)


@pytest.mark.parametrize("installed", [True, False], ids=["tools-installed", "tools-not-installed"])
@pytest.mark.parametrize("script", ["run-astro-check.sh", "run-lighthouse.sh", "run-lychee.sh"])
def test_a_script_that_needs_node_says_so(repo: Path, no_node_path: str, node_tool: Callable[[str], Path], script: str, *, installed: bool) -> None:
    """Without Node, a script that needs it fails with one line that says to install it."""
    for tool, command in (("astro-check", "astro-check"), ("lighthouse", "lhci")):
        tools: Path = node_tool(tool)
        if installed:
            install_fake_tool(tools, tool, command)
    install_fake_astro(repo)
    build_site(repo, {}, [])
    result: subprocess.CompletedProcess[str] = run_script(no_node_path, repo, script)
    assert result.returncode == 1
    assert re.fullmatch(r"\*\*\* run-[a-z-]+\.sh: node isn't installed: install Node, at the major version in \.nvmrc\n", result.stderr), result.stderr


def test_installing_a_node_tool_needs_npm(repo: Path, run: Run, node_tool: Callable[[str], Path]) -> None:
    """With Node but no npm, installing a tool fails with one line, and leaves what's there."""
    tools: Path = node_tool("lighthouse")
    install_fake_tool(tools, "lighthouse", "lhci")
    (tools / "installed.json").write_text("{}\n")  # another release's
    result: subprocess.CompletedProcess[str] = run(repo, "run-install-node-tool.sh", "lighthouse", "lhci")
    assert result.returncode == 1
    assert result.stderr == "*** run-install-node-tool.sh: npm, which comes with Node, isn't installed: install Node, at the major version in .nvmrc\n"
    assert (tools / "installed.json").read_text() == "{}\n"


# --- astro check (website pack)


def install_fake_astro(repo: Path, status: int = 0) -> None:
    """Put an astro that only says it ran, then exits with ``status``, in ``repo``'s node_modules."""
    manifest: Path = repo / "node_modules" / "astro" / "package.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(json.dumps({"name": "astro"}))
    astro: Path = repo / "node_modules" / ".bin" / "astro"
    astro.parent.mkdir()
    astro.write_text(f'#!/bin/bash\necho "fake astro $* NODE_ENV=${{NODE_ENV:-}}"\nexit {status}\n')
    astro.chmod(0o755)


def test_astro_check_runs_the_sites_astro_and_jetstreams_check(repo: Path, run: Run, node_tool: Callable[[str], Path]) -> None:
    """The hook generates the types with the site's own astro, then checks with jetstream's @astrojs/check, both in production mode, as astro check does."""
    install_fake_astro(repo)
    install_fake_tool(node_tool("astro-check"), "astro-check", "astro-check")
    result: subprocess.CompletedProcess[str] = run(repo, "run-astro-check.sh")
    assert result.returncode == 0, result.stderr
    assert result.stdout == "fake astro sync NODE_ENV=production\nfake astro-check --root . NODE_ENV=production\n"


def test_astro_check_fails_when_the_types_cant_be_generated(repo: Path, run: Run, node_tool: Callable[[str], Path]) -> None:
    """A failed astro sync, such as for bad front matter, fails the hook."""
    install_fake_astro(repo, status=1)
    install_fake_tool(node_tool("astro-check"), "astro-check", "astro-check")
    result: subprocess.CompletedProcess[str] = run(repo, "run-astro-check.sh")
    assert result.returncode == 1
    assert "fake astro-check" not in result.stdout


def test_astro_check_needs_astro(repo: Path, run: Run) -> None:
    """Without the site's astro, the hook fails, saying so."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-astro-check.sh")
    assert result.returncode == 1
    assert "astro isn't in node_modules" in result.stderr


def test_astro_check_rejects_arguments(repo: Path, run: Run) -> None:
    """The script takes no arguments."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-astro-check.sh", "--watch")
    assert result.returncode == 1
    assert "usage: run-astro-check.sh" in result.stderr


def test_astro_check_pins_typescript_without_listing_it() -> None:
    """TypeScript is @astrojs/check's peer, so npm picks one it supports and Dependabot doesn't propose one it doesn't; the lockfile pins it."""
    lockfile: dict[str, Any] = json.loads((NODE / "astro-check" / "package-lock.json").read_text())
    assert set(lockfile["packages"][""]["dependencies"]) == {"@astrojs/check"}
    assert "version" in lockfile["packages"]["node_modules/typescript"]


# --- Lighthouse (website pack)

GOOD_PAGE: Final[str] = (
    '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
    '<title>Home</title><meta name="description" content="A page that meets every budget."></head>'
    "<body><main><h1>Home</h1><p>Nothing here but text.</p></main></body></html>"
)
LIGHTHOUSE: Final[bool] = "JETSTREAM_LIGHTHOUSE" in os.environ  # set by lighthouse.yaml; jetstream lint leaves these tests out, as they're slow
needs_lighthouse: Final[pytest.MarkDecorator] = pytest.mark.skipif(not LIGHTHOUSE, reason="runs Lighthouse: set JETSTREAM_LIGHTHOUSE")
CHROME: Final[str | None] = next((found for name in ("google-chrome-stable", "google-chrome") if (found := shutil.which(name))), None)


def test_lighthouse_needs_a_built_site(repo: Path, run: Run) -> None:
    """Without dist/, the script says to build the site first."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-lighthouse.sh")
    assert result.returncode == 1
    assert "no dist/: build the site first" in result.stderr


def test_lighthouse_rejects_arguments(repo: Path, run: Run) -> None:
    """The script takes no arguments."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-lighthouse.sh", "--fast")
    assert result.returncode == 1
    assert "usage: run-lighthouse.sh" in result.stderr


@pytest.mark.integration  # installs Lighthouse CI from jetstream's lockfile, and runs Chrome
@needs_lighthouse
@pytest.mark.parametrize(
    ("page", "passes"),
    [(GOOD_PAGE, True), ("<html><body><p>No title, language or description.</p></body></html>", False)],
    ids=["meets-the-budgets", "misses-them"],
)
def test_lighthouse_checks_the_budgets_under_the_base(repo: Path, page: str, *, passes: bool) -> None:
    """Lighthouse audits the built site, served under its base, and fails a page that misses a budget."""
    (repo / "astro.config.mjs").write_text('export default {"site": "https://example.org", "base": "/docs"};\n')
    (repo / "dist").mkdir()
    (repo / "dist" / "index.html").write_text(page)
    result: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603 (only the test's own arguments)
        [str(VENV_BIN / "run-lighthouse.sh")],
        cwd=repo,
        env={"PATH": f"{VENV_BIN}:{os.environ['PATH']}", "HOME": str(repo.parent), "CHROME_PATH": str(CHROME)},  # Node and npm, wherever setup-node put them
        capture_output=True,
        text=True,
        check=False,
    )
    assert "http://localhost:" in result.stdout + result.stderr  # Lighthouse CI's own server
    assert "/docs/" in result.stdout + result.stderr
    assert (result.returncode == 0) is passes, result.stdout + result.stderr


@pytest.fixture(scope="module")
def lhci(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return Lighthouse CI's lhci, installed from jetstream's lockfile."""
    tools: Path = tmp_path_factory.mktemp("lhci") / "node"
    shutil.copytree(NODE / "lighthouse", tools)
    subprocess.run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--loglevel=error"], cwd=tools, check=True)  # noqa: S607 (npm, wherever setup-node put it)
    return tools / "node_modules" / ".bin" / "lhci"


@pytest.mark.integration  # installs Lighthouse CI from jetstream's lockfile
@needs_lighthouse
@pytest.mark.parametrize("category", ["performance", "accessibility", "best-practices", "seo"])
@pytest.mark.parametrize(
    ("scores", "passes"),
    [((0.80, 0.85, 1.0), False), ((0.80, 1.0, 1.0), True)],
    ids=["only-the-best-run-meets-it", "only-the-worst-run-misses-it"],
)
def test_lighthouse_budgets_are_for_the_median_run(lhci: Path, tmp_path: Path, category: str, scores: tuple[float, ...], *, passes: bool) -> None:
    """A category's median score must meet its budget, not its best or its worst."""
    reports: Path = tmp_path / ".lighthouseci"
    reports.mkdir()
    for run_number, score in enumerate(scores):
        categories: dict[str, Any] = {name: {"id": name, "score": score if name == category else 1.0} for name in ("performance", "accessibility", "best-practices", "seo")}
        report: dict[str, Any] = {"finalUrl": "http://localhost/", "categories": categories, "audits": {}}
        (reports / f"lhr-{run_number}.json").write_text(json.dumps(report))
    result: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603 (only the test's own arguments)
        [str(lhci), "assert", f"--config={NODE / 'lighthouse' / 'lighthouserc.json'}"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert "3 total run(s)" in result.stderr
    assert (result.returncode == 0) is passes, result.stdout + result.stderr
    assert (f"categories.{category} failure" in re.sub(r"\x1b\[\d*m", "", result.stderr)) is not passes, result.stderr


# --- npm licenses (website pack)


def test_npm_licenses_passes_allowed_product_dependencies(repo: Path, run: Run) -> None:
    """A lockfile whose product dependencies have allowed licenses passes, whatever its dev dependencies' licenses."""
    lockfile: npm_licenses.Lockfile = {
        "lockfileVersion": 3,
        "packages": {
            "": {"dependencies": {"a": "1.0.0"}, "devDependencies": {"b": "1.0.0"}},
            "node_modules/a": {"version": "1.0.0", "license": "MIT"},
            "node_modules/b": {"version": "1.0.0", "license": "GPL-3.0-only", "dev": True},
        },
    }
    add(repo, {"package-lock.json": json.dumps(lockfile)})
    result: subprocess.CompletedProcess[str] = run(repo, "run-npm-licenses.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_npm_licenses_fails_naming_the_package(repo: Path, run: Run) -> None:
    """A product dependency with a license licensing.md doesn't allow fails, naming the package and its license."""
    lockfile: npm_licenses.Lockfile = {"lockfileVersion": 3, "packages": {"": {"dependencies": {"a": "1.0.0"}}, "node_modules/a": {"version": "1.0.0", "license": "GPL-3.0-only"}}}
    add(repo, {"package-lock.json": json.dumps(lockfile)})
    result: subprocess.CompletedProcess[str] = run(repo, "run-npm-licenses.sh")
    assert result.returncode == 1
    assert "node_modules/a 1.0.0: GPL-3.0-only isn't allowed in a direct product dependency" in result.stdout
    assert "licensing.md" in result.stderr


def test_npm_licenses_needs_a_lockfile(repo: Path, run: Run) -> None:
    """Without package-lock.json, the check fails, saying so."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-npm-licenses.sh")
    assert result.returncode == 1
    assert "no package-lock.json" in result.stderr


# --- lychee (website pack)

BASE_PAGE: Final[str] = '<html lang="en"><head><title>Home</title></head><body><h1 id="top">Home</h1>{links}</body></html>'


def build_site(repo: Path, config: dict[str, str], links: list[str]) -> None:
    """Write an Astro config with ``config``'s keys, and a dist/ as astro build would, with ``links`` on its home page and an about page."""
    (repo / "astro.config.mjs").write_text(f"export default {json.dumps(config)};\n")
    page: str = BASE_PAGE.format(links="".join(f'<a href="{link}">link</a>' for link in links))
    (repo / "dist" / "about").mkdir(parents=True)
    (repo / "dist" / "index.html").write_text(page)
    (repo / "dist" / "about" / "index.html").write_text('<html lang="en"><head><title>About</title></head><body><h1 id="team">About</h1></body></html>')


SITE: Final[str] = "https://example.org"
LYCHEE_BROKEN_LINKS: Final[int] = 2  # lychee's exit code when a link is broken


@pytest.mark.parametrize(
    ("config", "links"),
    [
        ({}, ["/about/", "/about/#team", "#top", "about/"]),
        ({"site": SITE, "base": "/docs"}, ["/docs/about/", "/docs/about/#team", "#top", f"{SITE}/docs/about/", "//example.org/docs/about/"]),
        ({"site": f"{SITE}/", "base": "/a/b/"}, ["/a/b/about/", f"{SITE}/a/b/about/#team"]),
    ],
    ids=["no-base", "base", "nested-base-with-slashes"],
)
def test_lychee_passes_the_sites_own_links(repo: Path, run: Run, config: dict[str, str], links: list[str]) -> None:
    """Root-relative links under the site's base, and absolute and scheme-relative links to the site itself, are checked against dist/."""
    build_site(repo, config, links)
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "link",
    ["/docs/missing/", "/docs/about/#nowhere", "#nowhere", "/about/", f"{SITE}/docs/missing/", "//example.org/docs/missing/"],
    ids=["missing-page", "missing-fragment", "missing-local-fragment", "outside-the-base", "missing-absolute", "missing-scheme-relative"],
)
def test_lychee_fails_a_broken_link(repo: Path, run: Run, link: str) -> None:
    """A link to a page or #fragment that isn't in dist/ fails, offline."""
    build_site(repo, {"site": SITE, "base": "/docs"}, [link])
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout


def test_lychee_reads_the_repos_lycheeignore(repo: Path, run: Run) -> None:
    """A link matching a regular expression in .lycheeignore isn't checked, and any other still is."""
    build_site(repo, {"site": SITE, "base": "/docs"}, ["/docs/missing/", "/docs/gone/"])
    (repo / ".lycheeignore").write_text("/missing$\n")
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout
    (repo / ".lycheeignore").write_text("/missing$\n/gone$\n")
    result = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("site", [f"{SITE}:443", "https://EXAMPLE.org/"], ids=["default-port", "upper-case-host"])
def test_lychee_checks_the_sites_own_links_however_site_is_written(repo: Path, run: Run, site: str) -> None:
    """The Astro config's site is compared as lychee writes URLs, so a broken absolute link to the site itself still fails offline rather than being skipped."""
    build_site(repo, {"site": site, "base": "/docs"}, [f"{SITE}/docs/missing/"])
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout


@pytest.mark.parametrize("link", ["https://[2001:db8::1]/docs/missing/", "//[2001:db8::1]/docs/missing/"], ids=["absolute", "scheme-relative"])
def test_lychee_checks_the_sites_own_links_when_its_host_is_an_ipv6_address(repo: Path, run: Run, link: str) -> None:
    """A site whose host is an IPv6 literal, whose brackets are regex metacharacters, has its own broken links fail offline rather than be skipped."""
    build_site(repo, {"site": "https://[2001:DB8:0::1]", "base": "/docs"}, [link])
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout


@pytest.mark.parametrize(
    ("config", "links"),
    [
        ({}, ["../", "../about/", "../../about/#team"]),
        ({"site": SITE, "base": "/docs"}, ["./about/", "../docs/about/", "../../docs/about/#team"]),
    ],
    ids=["no-base", "base"],
)
def test_lychee_resolves_a_relative_link_against_the_pages_deployed_url(repo: Path, run: Run, config: dict[str, str], links: list[str]) -> None:
    """A relative link that goes up past the site's root stops there, as a browser resolves it, rather than leaving dist/."""
    build_site(repo, config, links)
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("config", "link"),
    [
        ({}, "../package.json"),
        ({}, "../dist/about/"),
        ({"site": SITE, "base": "/docs"}, "../about/"),
    ],
    ids=["file-beside-dist", "dist-itself", "outside-the-base"],
)
def test_lychee_fails_a_relative_link_that_is_missing_from_the_deployed_site(repo: Path, run: Run, config: dict[str, str], link: str) -> None:
    """A relative link to a file outside dist/, which isn't deployed, fails even if the file is in the repo."""
    build_site(repo, config, [link])
    (repo / "package.json").write_text("{}\n")
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout


def test_lychee_reads_a_typescript_config(repo: Path, run: Run) -> None:
    """An astro.config.ts is read by stripping its types."""
    build_site(repo, {}, ["/docs/about/"])
    (repo / "astro.config.mjs").unlink()
    (repo / "astro.config.ts").write_text('const base: string = "/docs";\n\nexport default { site: "https://example.org", base };\n')
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr


def test_lychee_says_what_to_do_about_a_typescript_enum(repo: Path, run: Run) -> None:
    """An astro.config.ts that Node can't strip, such as one with an enum, fails with a message saying what to use instead."""
    build_site(repo, {}, [])
    (repo / "astro.config.mjs").unlink()
    (repo / "astro.config.ts").write_text('enum Paths {\n    Docs = "/docs",\n}\n\nexport default { site: "https://example.org", base: Paths.Docs };\n')
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 1
    assert "astro.config.ts uses TypeScript that Node can only compile, not strip, such as an enum; use a const object instead" in result.stderr


def test_lychee_offline_skips_a_scheme_relative_link_to_another_site(repo: Path, run: Run) -> None:
    """A scheme-relative link (//host/path) is another site's, not a missing local file, so offline it's skipped."""
    build_site(repo, {"site": SITE}, ["//www.iana.org/"])
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 Excluded" in result.stdout


def test_lychee_offline_skips_other_sites(repo: Path, run: Run) -> None:
    """Without --external, a link to another site isn't checked (and the test makes no network request)."""
    build_site(repo, {}, ["https://www.iana.org/"])
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0
    assert "1 Excluded" in result.stdout


def write_manifest(repo: Path, path: str, manifest: dict[str, Any]) -> None:
    """Write ``manifest`` into dist/ at ``path``, as a site's public/ would put it there."""
    (repo / "dist" / path).parent.mkdir(parents=True, exist_ok=True)
    (repo / "dist" / path).write_text(json.dumps(manifest))
    (repo / "dist" / "icon.png").write_bytes(b"")


@pytest.mark.parametrize(
    ("config", "path", "manifest"),
    [
        ({"site": SITE, "base": "/docs"}, "manifest.webmanifest", {"start_url": "./", "scope": "./", "icons": [{"src": "icon.png"}], "shortcuts": [{"url": "about/", "icons": [{"src": "/docs/icon.png"}]}]}),
        ({}, "manifest.webmanifest", {"start_url": "/", "icons": [{"src": "icon.png"}]}),
        ({"site": SITE, "base": "/docs"}, "about/manifest.json", {"start_url": "../", "icons": [{"src": f"{SITE}/docs/icon.png"}, {"src": "https://www.iana.org/icon.png"}]}),
        ({"site": SITE, "base": "/docs"}, "manifest.webmanifest", {"start_url": "about/index.html#team", "scope": "app/"}),  # scope is a prefix, not a page: dist/app/ needn't exist
    ],
    ids=["base", "no-site-or-base", "manifest-json-in-a-folder", "fragment-and-a-scope-with-no-page"],
)
def test_lychee_passes_a_web_app_manifests_links(repo: Path, run: Run, config: dict[str, str], path: str, manifest: dict[str, Any]) -> None:
    """The links in a web app manifest are resolved against the manifest's own URL, as a browser resolves them, and checked against dist/."""
    build_site(repo, config, [])
    write_manifest(repo, path, manifest)
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    "manifest",
    [{"icons": [{"src": "icon-missing.png"}]}, {"start_url": "missing/"}, {"start_url": "about/index.html#nowhere"}, {"shortcuts": [{"url": "./", "icons": [{"src": "/icon.png"}]}]}],
    ids=["missing-icon", "missing-start-url", "missing-fragment", "shortcut-icon-outside-the-base"],
)
def test_lychee_fails_a_broken_link_in_a_web_app_manifest(repo: Path, run: Run, manifest: dict[str, Any]) -> None:
    """A link in a web app manifest to a file that isn't in dist/ fails, offline."""
    build_site(repo, {"site": SITE, "base": "/docs"}, [])
    write_manifest(repo, "manifest.webmanifest", manifest)
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == LYCHEE_BROKEN_LINKS
    assert "1 Error" in result.stdout
    assert "manifest.webmanifest.html" in result.stdout


@pytest.mark.parametrize(
    ("setup", "message"),
    [
        ("no-dist", "no dist/: build the site first"),
        ("no-config", "no astro.config.mjs"),
    ],
)
def test_lychee_needs_a_built_site_and_its_config(repo: Path, run: Run, setup: str, message: str) -> None:
    """Without dist/ or an Astro config, the script says what's missing."""
    build_site(repo, {}, [])
    if setup == "no-dist":
        shutil.rmtree(repo / "dist")
    else:
        (repo / "astro.config.mjs").unlink()
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh")
    assert result.returncode == 1
    assert message in result.stderr


def test_lychee_rejects_unknown_arguments(repo: Path, run: Run) -> None:
    """Only --external is accepted."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-lychee.sh", "--offline")
    assert result.returncode == 1
    assert "usage: run-lychee.sh [--external]" in result.stderr


# --- what a site publishes (website pack)


def test_check_dist_passes_a_clean_site(repo: Path, run: Run) -> None:
    """A built site with nothing it shouldn't publish passes; dist/ is usually gitignored, and is checked anyway."""
    build_site(repo, {}, ["/about/"])
    (repo / ".gitignore").write_text("dist/\n")
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-dist.sh")
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("name", "content", "found", "message"),
    [
        ("config.js", 'const token = "ghp_' + "Z3x9Qm2LkP7vR4tY8wN1bC6dF0hJ5sA2eG7u" + '";\n', "leaks found", "a secret in dist/"),
        ("_astro/a.js.map", "{}\n", "dist/_astro/a.js.map: a source map", "what a site shouldn't publish"),
        (".env", "KEY=1\n", "dist/.env: a hidden file", "what a site shouldn't publish"),
    ],
    ids=["secret", "source-map", "hidden-file"],
)
def test_check_dist_fails_what_a_site_shouldnt_publish(repo: Path, run: Run, name: str, content: str, found: str, message: str) -> None:
    """A secret, a source map or a hidden file in dist/ fails, naming it and saying what to do."""
    build_site(repo, {}, [])
    (repo / "dist" / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / "dist" / name).write_text(content)
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-dist.sh")
    assert result.returncode == 1
    assert found in result.stdout + result.stderr
    assert message in result.stderr


def test_check_dist_fails_an_image_with_metadata(repo: Path, run: Run) -> None:
    """A PNG with a text chunk, as an editor leaves its name or the author's, fails."""
    build_site(repo, {}, [])
    signature: bytes = b"\x89PNG\r\n\x1a\n"
    text: bytes = b"tEXt" + b"Author\x00someone"
    (repo / "dist" / "logo.png").write_bytes(signature + len(text[4:]).to_bytes(4) + text + b"\x00" * 4)
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-dist.sh")
    assert result.returncode == 1
    assert "dist/logo.png: metadata in the image (tEXt)" in result.stdout


def test_check_dist_needs_a_built_site(repo: Path, run: Run) -> None:
    """Without dist/, the script says to build the site first."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-dist.sh")
    assert result.returncode == 1
    assert "no dist/: build the site first" in result.stderr


def test_check_dist_rejects_arguments(repo: Path, run: Run) -> None:
    """The script takes no arguments."""
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-dist.sh", "dist")
    assert result.returncode == 1
    assert "usage: run-check-dist.sh" in result.stderr


# --- unit-tests


def test_unit_tests_pass_when_there_are_no_tests(repo: Path, run: Run) -> None:
    """A repo with no tests passes, though pytest exits 5 when it collects none."""
    assert run(repo, "run-unit-tests.sh").returncode == 0


def test_unit_tests_fail_a_failing_test_but_skip_integration_tests(repo: Path, run: Run) -> None:
    """A failing test fails the hook, and a test marked integration isn't run."""
    add(
        repo,
        {
            "pyproject.toml": '[tool.pytest.ini_options]\nmarkers = ["integration: slow"]\n',
            "tests/test_a.py": ("import pytest\n\n\ndef test_fails():\n    assert False\n\n\n@pytest.mark.integration\ndef test_integration():\n    assert False\n"),
        },
    )
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode == 1
    assert "1 failed, 1 deselected" in result.stdout


def test_integration_tests_run_only_the_integration_tests(repo: Path, run: Run) -> None:
    """run-integration-tests.sh runs the tests marked integration, and only those, in pytest-xdist workers."""
    add(
        repo,
        {
            "pyproject.toml": '[tool.pytest.ini_options]\nmarkers = ["integration: slow"]\n',
            "tests/test_a.py": ("import pytest\n\n\ndef test_unit():\n    assert False\n\n\n@pytest.mark.integration\ndef test_integration():\n    assert False\n"),
        },
    )
    result: subprocess.CompletedProcess[str] = run(repo, "run-integration-tests.sh")
    assert result.returncode == 1
    assert re.search(r"^created: (\d+)/\1 workers?$", result.stdout, re.MULTILINE), result.stdout
    assert re.search(r"^=+ 1 failed in ", result.stdout, re.MULTILINE), result.stdout


# One integration test that passes, and one marked gpu that fails.
GPU_TESTS: Final[dict[str, str]] = {
    "pyproject.toml": '[tool.pytest.ini_options]\nmarkers = ["integration: slow", "gpu: needs a GPU"]\n',
    "tests/test_a.py": ("import pytest\n\n\n@pytest.mark.integration\ndef test_cpu():\n    pass\n\n\n@pytest.mark.integration\n@pytest.mark.gpu\ndef test_gpu():\n    assert False\n"),
}
NO_GPU: Final[str] = "no GPU found (nvidia-smi -L): leaving out the tests marked gpu"


def fake_nvidia_smi(system_path: str, tmp_path: Path, status: int) -> str:
    """Return system_path with an nvidia-smi first that exits ``status``."""
    bin_dir: Path = tmp_path / "nvidia-smi-bin"
    bin_dir.mkdir()
    script: Path = bin_dir / "nvidia-smi"
    script.write_text(f"#!/usr/bin/env bash\nexit {status}\n")
    script.chmod(0o755)
    return f"{bin_dir}:{system_path}"


def test_integration_tests_run_the_gpu_tests_where_there_is_a_gpu(repo: Path, system_path: str, tmp_path: Path) -> None:
    """When nvidia-smi -L sees a GPU, the tests marked gpu run too."""
    add(repo, GPU_TESTS)
    result: subprocess.CompletedProcess[str] = run_script(fake_nvidia_smi(system_path, tmp_path, 0), repo, "run-integration-tests.sh")
    assert result.returncode == 1
    assert re.search(r"^=+ 1 failed, 1 passed in ", result.stdout, re.MULTILINE), result.stdout
    assert NO_GPU not in result.stderr


def test_integration_tests_run_the_gpu_tests_in_one_worker(repo: Path, system_path: str, tmp_path: Path) -> None:
    """The tests marked gpu, in two modules, all run in the same pytest-xdist worker."""
    workers: Path = tmp_path / "workers"
    workers.mkdir()
    module: str = f"""import os
import pathlib
import time

import pytest


@pytest.mark.integration
@pytest.mark.gpu
@pytest.mark.parametrize("i", range(4))
def test_gpu(i):
    pathlib.Path({str(workers)!r}, os.environ["PYTEST_XDIST_WORKER"]).touch()
    time.sleep(0.1)  # long enough for other workers to take some, if they could
"""
    add(repo, {"pyproject.toml": GPU_TESTS["pyproject.toml"], "tests/test_a.py": module, "tests/test_b.py": module})
    result: subprocess.CompletedProcess[str] = run_script(fake_nvidia_smi(system_path, tmp_path, 0), repo, "run-integration-tests.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"^=+ 8 passed in ", result.stdout, re.MULTILINE), result.stdout
    assert len(list(workers.iterdir())) == 1


@pytest.mark.parametrize("nvidia_smi", ["fails", "missing"])
def test_integration_tests_leave_out_the_gpu_tests_without_a_gpu(repo: Path, system_path: str, tmp_path: Path, nvidia_smi: str) -> None:
    """When nvidia-smi -L fails, or there's no nvidia-smi, the tests marked gpu are left out, and the script says so."""
    path: str = fake_nvidia_smi(system_path, tmp_path, 9) if nvidia_smi == "fails" else system_path
    add(repo, GPU_TESTS)
    result: subprocess.CompletedProcess[str] = run_script(path, repo, "run-integration-tests.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert re.search(r"^=+ 1 passed in ", result.stdout, re.MULTILINE), result.stdout
    assert NO_GPU in result.stderr


def test_integration_tests_pass_when_only_gpu_tests_are_left_out(repo: Path, run: Run) -> None:
    """Without a GPU, a repo whose only integration tests are marked gpu passes, though pytest collects none."""
    add(repo, {"pyproject.toml": GPU_TESTS["pyproject.toml"], "tests/test_a.py": "import pytest\n\n\n@pytest.mark.integration\n@pytest.mark.gpu\ndef test_gpu():\n    assert False\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-integration-tests.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert NO_GPU in result.stderr


def test_integration_tests_pass_when_there_are_none(repo: Path, run: Run) -> None:
    """A repo with no integration tests passes, though pytest exits 5 when it collects none."""
    add(repo, {"tests/test_a.py": "def test_unit():\n    pass\n"})
    assert run(repo, "run-integration-tests.sh").returncode == 0


# The python pack's keys, with pytest importing a.py from the repo's root.
COVERAGE_PYPROJECT: Final[str] = PYTHON_PYPROJECT + '\n[tool.pytest.ini_options]\npythonpath = ["."]\n'
COVERED_MODULE: Final[str] = "def double(x):\n    return 2 * x\n"
COVERED_MODULE_TEST: Final[str] = "from a import double\n\n\ndef test_double():\n    assert double(2) == 4\n"


def test_unit_tests_pass_above_the_coverage_floor(repo: Path, run: Run) -> None:
    """With coverage installed, as the python pack does, the tests run under it and it reports."""
    add(repo, {"pyproject.toml": COVERAGE_PYPROJECT, "a.py": COVERED_MODULE, "tests/test_a.py": COVERED_MODULE_TEST})
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout
    assert re.search(r"^TOTAL .* 100%$", result.stdout, re.MULTILINE)


def test_unit_tests_fail_below_the_coverage_floor(repo: Path, run: Run) -> None:
    """Passing tests fail the hook when coverage is below fail_under; a file no test imports counts."""
    add(
        repo,
        {
            "pyproject.toml": COVERAGE_PYPROJECT,
            "a.py": COVERED_MODULE,
            "b.py": "def untested(x):\n" + "".join(f"    x = x + {i}\n" for i in range(10)) + "    return x\n",
            "tests/test_a.py": COVERED_MODULE_TEST,
        },
    )
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode != 0
    assert "1 passed" in result.stdout
    assert "b.py" in result.stdout
    assert "fail-under=80" in result.stdout


def test_unit_tests_count_untested_files_in_any_folder_but_installed_ones(repo: Path, run: Run) -> None:
    """An untested file counts in a folder with no __init__.py, but not in .venv, node_modules, a worktree, build or dist."""
    ignored: list[str] = [".venv/lib/foo/m.py", "node_modules/foo/m.py", "site/node_modules/foo/m.py", ".claude/worktrees/w/m.py", "build/lib/m.py", "dist/m.py"]
    add(repo, {"pyproject.toml": COVERAGE_PYPROJECT, "a.py": COVERED_MODULE, "tests/test_a.py": COVERED_MODULE_TEST})
    for path in ignored:  # git ignores them, so they aren't staged
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(COVERED_MODULE)
    clean: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert clean.returncode == 0, clean.stdout + clean.stderr
    assert re.search(r"^TOTAL .* 100%$", clean.stdout, re.MULTILINE), clean.stdout

    add(repo, {"scripts/deep/tool.py": COVERED_MODULE})
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode != 0
    assert "scripts/deep/tool.py" in result.stdout


UNDER_COVERED: Final[dict[str, str]] = {
    "a.py": COVERED_MODULE,
    "b.py": "def untested(x):\n" + "".join(f"    x = x + {i}\n" for i in range(10)) + "    return x\n",
    "tests/test_a.py": COVERED_MODULE_TEST,
}


def coverage_exception(days: int) -> str:
    """Return a ``[tool.jetstream.coverage]`` table lowering the floor to 10%, expiring ``days`` from today."""
    expires: dt.date = dt.datetime.now(tz=dt.UTC).date() + dt.timedelta(days=days)
    return f'\n[tool.jetstream.coverage]\nfail-under = 10\nexpires = {expires}\nreason = "tests being added"\n'


def test_unit_tests_pass_above_a_lowered_floor(repo: Path, run: Run) -> None:
    """An exception in [tool.jetstream.coverage] lowers the floor until it expires, and the hook says so."""
    add(repo, {"pyproject.toml": COVERAGE_PYPROJECT + coverage_exception(30), **UNDER_COVERED})
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode == 0, result.stdout + result.stderr
    assert "lowers the coverage floor to 10% until" in result.stderr
    assert "tests being added" in result.stderr


def test_unit_tests_fail_once_the_lowered_floor_expires(repo: Path, run: Run) -> None:
    """Once the exception has expired, the hook fails, saying so, whatever the coverage."""
    add(repo, {"pyproject.toml": COVERAGE_PYPROJECT + coverage_exception(-1), **UNDER_COVERED})
    result: subprocess.CompletedProcess[str] = run(repo, "run-unit-tests.sh")
    assert result.returncode == 1
    assert "[tool.jetstream.coverage] expired on" in result.stderr


def test_unit_tests_run_plain_pytest_without_coverage(repo: Path, run: Run, tmp_path: Path) -> None:
    """Without coverage installed next to it (core alone), the script runs pytest by itself."""
    bin_dir: Path = tmp_path / "core-bin"
    bin_dir.mkdir()
    shutil.copy(VENV_BIN / "run-unit-tests.sh", bin_dir)
    (bin_dir / "pytest").symlink_to(VENV_BIN / "pytest")
    add(repo, {"pyproject.toml": COVERAGE_PYPROJECT, "a.py": COVERED_MODULE, "tests/test_a.py": COVERED_MODULE_TEST})
    result: subprocess.CompletedProcess[str] = run(repo, str(bin_dir / "run-unit-tests.sh"))
    assert result.returncode == 0, result.stdout + result.stderr
    assert "1 passed" in result.stdout
    assert "TOTAL" not in result.stdout
    assert not (repo / ".coverage").exists()


# --- d2-compile and check-svg


def test_check_svg_passes_a_compiled_diagram_and_fails_a_stale_one(repo: Path, run: Run) -> None:
    """An SVG compiled from its D2 source passes, and fails once the source changes."""
    add(repo, {"docs/images/d2/flow.d2": "a -> b\n"})
    assert run(repo, "run-d2-compile.sh").returncode == 0
    git(repo, "add", ".")
    assert run(repo, "run-check-svg.sh").returncode == 0

    add(repo, {"docs/images/d2/flow.d2": "a -> c\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-svg.sh")
    assert result.returncode == 1
    assert "Stale SVG: docs/images/flow.svg" in result.stderr


def test_check_svg_fails_an_svg_without_a_source(repo: Path, run: Run) -> None:
    """An SVG in an images/ folder with no D2 source fails; one elsewhere isn't checked."""
    add(repo, {"docs/images/orphan.svg": '<svg xmlns="http://www.w3.org/2000/svg"/>\n', "logo.svg": "<svg/>\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-check-svg.sh")
    assert result.returncode == 1
    assert "Missing source: docs/images/orphan.svg" in result.stderr
    assert "logo.svg" not in result.stderr


def test_d2_compile_fails_a_source_outside_images_d2(repo: Path, run: Run) -> None:
    """A D2 source must be in an images/d2/ folder, so its SVG's place is known."""
    add(repo, {"docs/flow.d2": "a -> b\n"})
    result: subprocess.CompletedProcess[str] = run(repo, "run-d2-compile.sh")
    assert result.returncode == 1
    assert "outside an images/d2 directory: docs/flow.d2" in result.stderr


# --- no-commit-to-branch


def test_no_commit_to_branch(repo: Path, run: Run) -> None:
    """Committing on main fails, but on any other branch, a branch named as an argument, or a detached HEAD, it passes."""
    git(repo, "commit", "--quiet", "-m", "first")
    assert run(repo, "run-no-commit-to-branch.sh").returncode == 0  # on work

    git(repo, "checkout", "--quiet", "-b", "main")
    result: subprocess.CompletedProcess[str] = run(repo, "run-no-commit-to-branch.sh")
    assert result.returncode == 1
    assert "Don't commit directly to main" in result.stderr
    assert run(repo, "run-no-commit-to-branch.sh", "release").returncode == 0

    git(repo, "checkout", "--quiet", "--detach")
    assert run(repo, "run-no-commit-to-branch.sh").returncode == 0
