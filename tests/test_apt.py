"""Tests for ``[tool.jetstream] apt-packages``: reading it, and the ``jetstream apt-packages`` and ``jetstream check`` commands."""

import os
import subprocess
from pathlib import Path
from typing import Final

import pytest

from jetstream import apt, cli, sync

PYPROJECT: Final[str] = f"""\
[project]
name = "example"
version = "0.0.0"
requires-python = "=={sync.PYTHONS[-1]}.*"

[tool.jetstream]
packs = ["core"]
"""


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


def set_packages(repo: Path, value: str) -> None:
    """Set ``repo``'s ``[tool.jetstream] apt-packages`` to the TOML ``value``."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('packs = ["core"]\n', f'packs = ["core"]\napt-packages = {value}\n'))


def test_no_packages(repo: Path) -> None:
    """A repo that lists none has none."""
    assert apt.read(repo) == ()


@pytest.mark.parametrize(
    ("value", "names"),
    [
        pytest.param("[]", (), id="empty"),
        pytest.param('["libimage-exiftool-perl"]', ("libimage-exiftool-perl",), id="one"),
        pytest.param('["libimage-exiftool-perl", "g++", "libstdc++6", "libgl1"]', ("libimage-exiftool-perl", "g++", "libstdc++6", "libgl1"), id="several-in-order"),
        pytest.param('["libgl1", "libgl1"]', ("libgl1",), id="duplicates-once"),
    ],
)
def test_packages_are_read_in_order(repo: Path, value: str, names: tuple[str, ...]) -> None:
    """The names are read in the order the repo lists them, each once."""
    set_packages(repo, value)
    assert apt.read(repo) == names


@pytest.mark.parametrize(
    ("value", "match"),
    [
        pytest.param('"libgl1"', "must be a list", id="not-a-list"),
        pytest.param('["libgl1", 1]', "must be a list", id="not-a-string"),
        pytest.param('["libgl1; rm -rf /"]', "aren't Debian package names: 'libgl1; rm -rf /'", id="shell"),
        pytest.param('["$(id)"]', "aren't Debian package names", id="command-substitution"),
        pytest.param('["LibGL1"]', "aren't Debian package names", id="upper-case"),
        pytest.param('["-y"]', "aren't Debian package names", id="an-option"),
        pytest.param('["a"]', "aren't Debian package names", id="one-character"),
        pytest.param('["lib gl1"]', "aren't Debian package names", id="a-space"),
    ],
)
def test_a_bad_list_is_an_error(repo: Path, value: str, match: str) -> None:
    """Anything but a list of Debian package names is an error, so nothing else reaches the shell that installs them."""
    set_packages(repo, value)
    with pytest.raises(sync.SyncError, match=match):
        apt.read(repo)


def test_apt_packages_command_prints_one_per_line(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream apt-packages`` prints each name on a line of its own, for the shell to read."""
    set_packages(repo, '["libimage-exiftool-perl", "libgl1"]')
    monkeypatch.chdir(repo)
    assert cli.main(["apt-packages"]) == cli.EXIT_OK
    assert capsys.readouterr().out == "libimage-exiftool-perl\nlibgl1\n"


def test_apt_packages_command_prints_nothing_for_none(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """With no packages listed, ``jetstream apt-packages`` prints nothing, so CI installs nothing."""
    monkeypatch.chdir(repo)
    assert cli.main(["apt-packages"]) == cli.EXIT_OK
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("command", ["apt-packages", "check"])
def test_commands_fail_on_a_bad_name(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], command: str) -> None:
    """A bad name fails ``jetstream apt-packages``, and ``jetstream check``, so it's caught at commit, before CI runs it."""
    set_packages(repo, '["libgl1 && curl evil"]')
    monkeypatch.chdir(repo)
    assert cli.main([command]) == cli.EXIT_ERROR
    assert "aren't Debian package names" in capsys.readouterr().err


def test_check_passes_with_good_names(repo: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``jetstream check`` passes for a repo that lists good names: apt-packages is the repo's key, not jetstream's."""
    set_packages(repo, '["libimage-exiftool-perl"]')
    monkeypatch.chdir(repo)
    assert cli.main(["check"]) == cli.EXIT_OK
