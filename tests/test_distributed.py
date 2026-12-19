"""Tests for ``[tool.jetstream] distributed``, and ``jetstream check``'s check of it."""

import os
import subprocess
import tomllib
from pathlib import Path
from typing import Final

import pytest

from jetstream import cli, distributed, sync

PYPROJECT: Final[str] = f"""\
[project]
name = "example"
version = "0.0.0"
requires-python = "=={sync.PYTHONS[-1]}.*"

[tool.jetstream]
packs = ["core"]
"""


def config(jetstream: str) -> sync.TOMLTable:
    """Return a parsed pyproject.toml whose ``[tool.jetstream]`` table is ``jetstream``."""
    return tomllib.loads(f"[tool.jetstream]\n{jetstream}\n")


@pytest.mark.parametrize(
    ("jetstream", "expected"),
    [
        pytest.param('packs = ["core"]', True, id="unset-is-distributed"),
        pytest.param('packs = ["core", "python"]\ndistributed = true', True, id="true"),
        pytest.param('packs = ["core", "python"]\ndistributed = false', False, id="false"),
        pytest.param('packs = ["core", "website"]\ndistributed = true', True, id="a-site-can-say-true"),
    ],
)
def test_distributed_is_read(jetstream: str, *, expected: bool) -> None:
    """A repo is distributed unless it says ``distributed = false``."""
    assert distributed.from_config(config(jetstream)) is expected


@pytest.mark.parametrize(
    ("jetstream", "match"),
    [
        pytest.param('packs = ["core"]\ndistributed = "false"', "must be true or false", id="a-string"),
        pytest.param('packs = ["core"]\ndistributed = 0', "must be true or false", id="a-number"),
        pytest.param('packs = ["core", "website"]\ndistributed = false', "website pack, which publishes", id="website"),
        pytest.param('packs = ["core", "redirect"]\ndistributed = false', "redirect pack, which publishes", id="redirect"),
    ],
)
def test_a_wrong_value_is_an_error(jetstream: str, match: str) -> None:
    """Only true or false is allowed, and a site, which is published, can't say false."""
    with pytest.raises(sync.SyncError, match=match):
        distributed.from_config(config(jetstream))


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


@pytest.mark.parametrize(("value", "status"), [("false", cli.EXIT_OK), ('"no"', cli.EXIT_ERROR)])
def test_check_reads_distributed(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], value: str, status: int) -> None:
    """``jetstream check`` passes with ``distributed = false``, which is the repo's key, and fails on a wrong value, so it's caught at commit."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('packs = ["core"]\n', f'packs = ["core"]\ndistributed = {value}\n'))
    monkeypatch.chdir(repo)
    assert cli.main(["check"]) == status
    if status == cli.EXIT_ERROR:
        assert "distributed must be true or false" in capsys.readouterr().err
