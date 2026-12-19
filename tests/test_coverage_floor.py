"""Tests for ``[tool.jetstream.coverage]``, a repo's dated exception to the coverage floor."""

import datetime as dt
import os
import subprocess
import tomllib
from pathlib import Path
from typing import Final

import pytest

from jetstream import cli, coverage_floor, sync

TODAY: Final[dt.date] = dt.date(2026, 12, 7)

PYPROJECT: Final[str] = f"""\
[project]
name = "example"
version = "0.0.0"
requires-python = "=={sync.PYTHONS[-1]}.*"

[tool.jetstream]
packs = ["core"]
"""


def config(table: str) -> sync.TOMLTable:
    """Return a parsed pyproject.toml whose ``[tool.jetstream.coverage]`` table is ``table``."""
    return tomllib.loads(f"[tool.jetstream.coverage]\n{table}\n")


def test_no_exception() -> None:
    """A repo with no table has no exception."""
    assert coverage_floor.from_config(tomllib.loads('[tool.jetstream]\npacks = ["core"]\n'), TODAY) is None


@pytest.mark.parametrize(
    ("table", "expected"),
    [
        pytest.param('fail-under = 50\nexpires = 2027-03-31\nreason = "r"', coverage_floor.LoweredFloor(50.0, dt.date(2027, 3, 31), "r"), id="an-integer"),
        pytest.param('fail-under = 62.5\nexpires = 2027-06-08\nreason = "r"', coverage_floor.LoweredFloor(62.5, dt.date(2027, 6, 8), "r"), id="a-float-at-the-longest"),
        pytest.param('fail-under = 0\nexpires = 2026-12-01\nreason = "r"', coverage_floor.LoweredFloor(0.0, dt.date(2026, 12, 1), "r"), id="expired-is-still-read"),
    ],
)
def test_an_exception_is_read(table: str, expected: coverage_floor.LoweredFloor) -> None:
    """A well-formed table is read, even once it has expired, which the hook, not check, reports."""
    assert coverage_floor.from_config(config(table), TODAY) == expected


@pytest.mark.parametrize(
    ("table", "match"),
    [
        pytest.param('fail-under = 50\nexpires = 2027-03-31\nreason = "r"\nfloor = 1', "unknown key", id="unknown-key"),
        pytest.param('expires = 2027-03-31\nreason = "r"', "fail-under must be a number", id="no-fail-under"),
        pytest.param('fail-under = 90\nexpires = 2027-03-31\nreason = "r"', "can only lower the floor", id="raises-the-floor"),
        pytest.param('fail-under = -1\nexpires = 2027-03-31\nreason = "r"', "from 0 to 80", id="negative"),
        pytest.param('fail-under = true\nexpires = 2027-03-31\nreason = "r"', "must be a number", id="a-boolean"),
        pytest.param('fail-under = "50"\nexpires = 2027-03-31\nreason = "r"', "must be a number", id="a-string"),
        pytest.param('fail-under = 50\nreason = "r"', "expires must be a date", id="no-expires"),
        pytest.param('fail-under = 50\nexpires = "2027-03-31"\nreason = "r"', "expires must be a date", id="a-date-string"),
        pytest.param('fail-under = 50\nexpires = 2027-03-31T00:00:00\nreason = "r"', "expires must be a date", id="a-date-time"),
        pytest.param('fail-under = 50\nexpires = 2027-06-09\nreason = "r"', "more than 183 days away", id="too-far-away"),
        pytest.param("fail-under = 50\nexpires = 2027-03-31", "reason must say why", id="no-reason"),
        pytest.param('fail-under = 50\nexpires = 2027-03-31\nreason = " "', "reason must say why", id="a-blank-reason"),
    ],
)
def test_a_wrong_table_is_an_error(table: str, match: str) -> None:
    """Every key is needed, and the exception can only lower the floor, for at most MAX_DAYS, saying why."""
    with pytest.raises(sync.SyncError, match=match):
        coverage_floor.from_config(config(table), TODAY)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo with a pyproject.toml selecting the core pack, synced."""
    repo: Path = tmp_path / "repo"
    repo.mkdir()
    env: dict[str, str] = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    subprocess.run(["git", "init", "--quiet"], cwd=repo, env=env, check=True)  # noqa: S607 (git, wherever it is)
    (repo / "pyproject.toml").write_text(PYPROJECT)
    sync.sync(repo)
    return repo


def add_table(repo: Path, table: str) -> None:
    """Append a ``[tool.jetstream.coverage]`` table to ``repo``'s pyproject.toml."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text() + f"\n[tool.jetstream.coverage]\n{table}\n")


@pytest.mark.parametrize(
    ("table", "status", "out", "err"),
    [
        pytest.param(None, 0, "", "", id="none"),
        pytest.param('fail-under = 50\nexpires = 2027-03-31\nreason = "adopted at 51%"', 0, "50\n", "lowers the coverage floor to 50% until 2027-03-31: adopted at 51%", id="lowered"),
        pytest.param('fail-under = 50\nexpires = 2026-12-07\nreason = "r"', 0, "50\n", "until 2026-12-07", id="applies-on-its-last-day"),
        pytest.param('fail-under = 50\nexpires = 2026-12-06\nreason = "r"', 1, "", "expired on 2026-12-06: raise coverage to 80%, or renew", id="expired"),
        pytest.param('fail-under = 90\nexpires = 2027-03-31\nreason = "r"', 2, "", "can only lower the floor", id="wrong"),
    ],
)
def test_main_prints_the_floor_to_use(repo: Path, capsys: pytest.CaptureFixture[str], table: str | None, status: int, out: str, err: str) -> None:
    """The module prints the lowered floor for run-unit-tests.sh, fails once it has expired, and exits 2 if the table is wrong."""
    if table is not None:
        add_table(repo, table)
    assert coverage_floor.main(repo, TODAY) == status
    printed: tuple[str, str] = capsys.readouterr()
    assert printed[0] == out
    assert err in printed[1]


def test_check_fails_on_a_wrong_table(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream check`` fails on a wrong table, so it's caught at commit."""
    add_table(repo, 'fail-under = 50\nexpires = 2027-03-31\nreason = ""')
    monkeypatch.chdir(repo)
    assert cli.main(["check"]) == cli.EXIT_ERROR
    assert "reason must say why" in capsys.readouterr().err


def test_check_passes_a_good_table(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A good table is the repo's own, so ``jetstream check`` passes."""
    expires: dt.date = dt.datetime.now(tz=dt.UTC).date() + dt.timedelta(days=30)
    add_table(repo, f'fail-under = 50\nexpires = {expires}\nreason = "r"')
    monkeypatch.chdir(repo)
    assert cli.main(["check"]) == cli.EXIT_OK
