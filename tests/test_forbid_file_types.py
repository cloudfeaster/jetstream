"""Tests for the ``forbid-file-types`` hook's module, and ``jetstream check``'s check of ``[tool.jetstream.forbid-file-types]``."""

import os
import subprocess
import tomllib
from pathlib import Path
from typing import Final

import pytest

from jetstream import cli, forbid_file_types, sync
from jetstream.forbid_file_types import Settings

SHA: Final[str] = "0123456789abcdef0123456789abcdef01234567"
OTHER_SHA: Final[str] = SHA[::-1]

PYPROJECT: Final[str] = f"""\
[project]
name = "example"
version = "0.0.0"
requires-python = "=={sync.PYTHONS[-1]}.*"

[tool.jetstream]
packs = ["core"]
"""


@pytest.mark.parametrize("extension", ["pdf", "db", "sqlite", "sqlite3", "xlsx", "xls", "ods", "csv", "parquet"])
def test_jetstreams_types_are_forbidden(extension: str) -> None:
    """Each type on jetstream's list is forbidden, in any folder and whatever its case."""
    paths: list[str] = [f"a.{extension}", f"data/deep/a.{extension}", f"data/A.{extension.upper()}"]
    assert forbid_file_types.forbidden(paths, Settings()) == paths


def test_other_files_pass() -> None:
    """Other types pass, archives and names that only contain a forbidden extension included."""
    paths: list[str] = ["README.md", "a.zip", "a.csv.py", "csv", "data.csv/a.txt"]
    assert forbid_file_types.forbidden(paths, Settings()) == []


def test_extend_adds_to_jetstreams_types() -> None:
    """A repo's own types are forbidden too, whatever the case of the file or the glob, and jetstream's still are."""
    settings: Settings = Settings(extend=("*.feather", "*.Dta"))
    assert forbid_file_types.forbidden(["x/a.FEATHER", "a.dta", "a.csv", "a.txt"], settings) == ["x/a.FEATHER", "a.dta", "a.csv"]


@pytest.mark.parametrize(
    ("glob", "path", "allowed"),
    [
        pytest.param("tests/fixtures/*.csv", "tests/fixtures/a.csv", True, id="in-the-folder"),
        pytest.param("tests/fixtures/a.csv", "tests/fixtures/a.csv", True, id="one-file"),
        pytest.param("tests/fixtures/*", "tests/fixtures/a.feather", True, id="a-type-from-extend"),
        pytest.param("tests/**/*.csv", "tests/x/y/a.csv", True, id="any-depth"),
        pytest.param("tests/fixtures/*.csv", "tests/fixtures/a.pdf", False, id="another-type"),
        pytest.param("tests/fixtures/*.csv", "tests/fixtures/x/a.csv", False, id="a-folder-below"),
        pytest.param("tests/fixtures/*.csv", "x/tests/fixtures/a.csv", False, id="not-from-the-root"),
        pytest.param("*.csv", "data/a.csv", False, id="a-type-isnt-a-path"),
        pytest.param("", "a.csv", False, id="empty"),
    ],
)
def test_allow_matches_the_whole_path(glob: str, path: str, *, allowed: bool) -> None:
    """``allow`` lets a file through by its path from the root, whichever list its type is on."""
    settings: Settings = Settings(extend=("*.feather",), allow=(glob,))
    assert forbid_file_types.forbidden([path], settings) == ([] if allowed else [path])


@pytest.mark.parametrize(
    ("toml", "expected"),
    [
        pytest.param("", Settings(), id="no-table"),
        pytest.param("[tool.jetstream.forbid-file-types]", Settings(), id="empty-table"),
        pytest.param('[tool.jetstream.forbid-file-types]\nextend = ["*.feather"]\nallow = ["a/*.csv"]', Settings(("*.feather",), ("a/*.csv",)), id="both"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = "a.csv"\nreason = "r"', Settings(history=frozenset({(SHA, "a.csv")})), id="history"),
    ],
)
def test_settings_are_read(toml: str, expected: Settings) -> None:
    """Every key is read, and each is empty if unset."""
    assert forbid_file_types.from_config(tomllib.loads(toml)) == expected


@pytest.mark.parametrize(
    ("toml", "match"),
    [
        pytest.param('[tool.jetstream]\nforbid-file-types = ["*.feather"]', "must be a table", id="not-a-table"),
        pytest.param('[tool.jetstream.forbid-file-types]\nalow = ["a.csv"]', "unknown key.*: alow", id="unknown-key"),
        pytest.param('[tool.jetstream.forbid-file-types]\nextend = "*.feather"', "extend must be a list", id="extend-a-string"),
        pytest.param("[tool.jetstream.forbid-file-types]\nallow = [1]", "allow must be a list", id="allow-a-number"),
        pytest.param('[tool.jetstream.forbid-file-types]\nextend = ["data/*.bin"]', "can't match a file's name.*'data/", id="extend-a-path"),
        pytest.param('[tool.jetstream.forbid-file-types]\nextend = [""]', "can't match a file's name", id="extend-empty"),
        pytest.param('[tool.jetstream.forbid-file-types]\nhistory = ["a.csv"]', "history must be a list of tables", id="history-strings"),
        pytest.param("[tool.jetstream.forbid-file-types.history]", "history must be a list of tables", id="history-one-table"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = "a.csv"', "must have a commit, a path and a reason", id="history-no-reason"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = "a.csv"\nreason = " "', "reason must say why", id="history-blank-reason"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = 1\nreason = "r"', "must have a commit, a path and a reason", id="history-path-a-number"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = "a.csv"\nreason = "r"\nx = 1', "and nothing else", id="history-unknown-key"),
        pytest.param('[[tool.jetstream.forbid-file-types.history]]\ncommit = "0123456"\npath = "a.csv"\nreason = "r"', "must be a full commit SHA: '0123456'", id="history-short-sha"),
    ],
)
def test_a_wrong_table_is_an_error(toml: str, match: str) -> None:
    """A misspelled key, a value of the wrong type, or a type that could never match is an error, not ignored."""
    with pytest.raises(sync.SyncError, match=match):
        forbid_file_types.from_config(tomllib.loads(toml))


@pytest.mark.parametrize(
    ("pyproject", "listing", "status", "err"),
    [
        pytest.param(None, b"a.py\0", 0, "", id="passes"),
        pytest.param(None, b"a.py\0x y/\n.csv\0", 1, "Forbidden file type: x y/\n.csv\n", id="forbidden"),
        pytest.param(None, b"\xff.csv\0", 1, "Forbidden file type: \\xff.csv\n", id="not-utf-8"),
        pytest.param("[tool.jetstream.forbid-file-types]\nallow = 1", b"", 2, "allow must be a list", id="wrong-table"),
        pytest.param("[", b"", 2, "can't parse pyproject.toml", id="not-toml"),
    ],
)
def test_main(tmp_path: Path, capsys: pytest.CaptureFixture[str], pyproject: str | None, listing: bytes, status: int, err: str) -> None:
    """``main`` names each forbidden file, and tells one from wrong settings by its exit status."""
    if pyproject is not None:
        (tmp_path / "pyproject.toml").write_text(pyproject)
    assert forbid_file_types.main(tmp_path, listing, b"") == status
    assert err in capsys.readouterr().err


def history(*commits: tuple[str, ...]) -> bytes:
    """Return what ``git diff-tree --stdin -z`` prints for ``commits``, each a SHA and the paths it added."""
    return "".join(f"{sha}\0" + "".join(f":000000 100644 0000000 1111111 A\0{path}\0" for path in paths) for sha, *paths in commits).encode()


def test_history_exceptions_cover_one_path_in_one_commit() -> None:
    """An exception covers its path in its commit only; ``extend`` and ``allow`` apply to the history as to tracked files."""
    listing: bytes = history((SHA, "a.csv", "b.csv"), (OTHER_SHA, "a.csv", "x.feather", "ok/c.csv", "a.py"))
    settings: Settings = Settings(extend=("*.feather",), allow=("ok/*",), history=frozenset({(SHA, "a.csv")}))
    assert forbid_file_types.forbidden_in_history(listing, settings) == [(SHA, "b.csv"), (OTHER_SHA, "a.csv"), (OTHER_SHA, "x.feather")]


def test_main_fails_on_the_history_alone(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A file only in the history fails, naming its commit, without the advice for tracked files."""
    assert forbid_file_types.main(tmp_path, b"a.py\0", history((SHA, "a.csv"))) == 1
    err: str = capsys.readouterr().err
    assert f"Forbidden file type in the history: commit {SHA}: a.csv\n" in err
    assert "git rm --cached" not in err


@pytest.mark.parametrize(
    ("line", "status"),
    [
        pytest.param('allow = ["tests/fixtures/*.csv"]', cli.EXIT_OK, id="good"),
        pytest.param(f'[[tool.jetstream.forbid-file-types.history]]\ncommit = "{SHA}"\npath = "a.csv"\nreason = "r"', cli.EXIT_OK, id="good-history"),
        pytest.param('allowed = ["tests/fixtures/*.csv"]', cli.EXIT_ERROR, id="unknown-key"),
        pytest.param('allow = "tests/fixtures/*.csv"', cli.EXIT_ERROR, id="wrong-type"),
    ],
)
def test_check_reads_the_table(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], line: str, status: int) -> None:
    """``jetstream check`` passes with a good table, which is the repo's own, and fails on a wrong one."""
    env: dict[str, str] = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, env=env, check=True)  # noqa: S607 (git, wherever it is)
    pyproject: Path = tmp_path / "pyproject.toml"
    pyproject.write_text(PYPROJECT)
    sync.sync(tmp_path)
    pyproject.write_text(f"{pyproject.read_text()}\n[tool.jetstream.forbid-file-types]\n{line}\n")
    monkeypatch.chdir(tmp_path)
    assert cli.main(["check"]) == status
    assert (forbid_file_types.TABLE in capsys.readouterr().err) is (status != cli.EXIT_OK)
