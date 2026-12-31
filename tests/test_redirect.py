"""Tests for ``jetstream build-redirect``, the redirect pack's pages."""

from pathlib import Path
from typing import Final

import pytest
import tomlkit

from jetstream import cli, redirect, sync

TARGET: Final[str] = "https://example.com"


def write_pyproject(repo: Path, redirect_table: dict[str, object] | None) -> None:
    """Write ``repo``'s pyproject.toml, with the core and redirect packs, and ``redirect_table`` as its ``[tool.jetstream.redirect]``, if any."""
    jetstream: dict[str, object] = {"packs": ["core", "redirect"]}
    if redirect_table is not None:
        jetstream["redirect"] = redirect_table
    (repo / "pyproject.toml").write_text(tomlkit.dumps({"project": {"name": "example-redirect"}, "tool": {"jetstream": jetstream}}))


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo whose pyproject.toml sends its visitors to TARGET."""
    repo: Path = tmp_path / "repo"
    (repo / ".git").mkdir(parents=True)
    write_pyproject(repo, {"target": TARGET})
    return repo


def test_a_page_sends_the_browser_on_with_its_path() -> None:
    """A page replaces itself with the same path, query and fragment at the target, and sends browsers without JavaScript, and search engines, to the target's home page."""
    page: str = redirect.page(TARGET)
    assert page.startswith("<!DOCTYPE html>\n")
    assert 'location.replace("https://example.com" + location.pathname + location.search + location.hash);' in page
    assert '<noscript><meta http-equiv="refresh" content="0; url=https://example.com/"></noscript>' in page  # a refresh outside noscript could cut the script's redirect short
    assert '<link rel="canonical" href="https://example.com/">' in page
    assert '<a href="https://example.com/">example.com</a>' in page


def test_build_writes_the_home_page_and_the_404_page(repo: Path, tmp_path: Path) -> None:
    """The same page is the home page and the 404 page, which Pages serves for every other path."""
    out: Path = tmp_path / "site"
    assert redirect.build(repo, out) == [out / "index.html", out / "404.html"]
    assert (out / "index.html").read_text() == redirect.page(TARGET)
    assert (out / "404.html").read_text() == redirect.page(TARGET)
    assert sorted(path.name for path in out.iterdir()) == ["404.html", "index.html"]


@pytest.mark.parametrize(
    ("redirect_table", "message"),
    [
        (None, r"pyproject.toml needs \[tool.jetstream.redirect\] target"),
        ({}, r"pyproject.toml needs \[tool.jetstream.redirect\] target"),
        ({"target": 1}, "isn't"),
        ({"target": "http://example.com"}, "isn't"),
        ({"target": "https://example.com/"}, "isn't"),
        ({"target": "https://example.com/about"}, "isn't"),
        ({"target": "https://example.com?a=1"}, "isn't"),
        ({"target": "https://Example.com"}, "isn't"),
        ({"target": "https://localhost"}, "isn't"),
        ({"target": "https://user@example.com"}, "isn't"),
        ({"target": 'https://example.com"+alert(1)+"'}, "isn't"),
        ({"target": "https://example.com\n"}, "isn't"),
        ({"target": TARGET, "other": 1}, r"unknown key in \[tool.jetstream.redirect\]: other"),
    ],
)
def test_build_rejects_a_bad_target(repo: Path, tmp_path: Path, redirect_table: dict[str, object] | None, message: str) -> None:
    """The target must be https:// and a lowercase domain, nothing more, so it can go into a page as it is; and the table has no other key, so a misspelt one isn't ignored."""
    write_pyproject(repo, redirect_table)
    with pytest.raises(sync.SyncError, match=message):
        redirect.build(repo, tmp_path / "site")
    assert not (tmp_path / "site").exists()


def test_cli_build_redirect_says_what_it_wrote(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream build-redirect <dir>`` writes the pages into the folder and names each one."""
    monkeypatch.chdir(repo)
    out: Path = tmp_path / "site"
    assert cli.main(["build-redirect", str(out)]) == cli.EXIT_OK
    assert capsys.readouterr().out == f"jetstream build-redirect: wrote {out / 'index.html'}\njetstream build-redirect: wrote {out / '404.html'}\n"


def test_cli_build_redirect_reports_a_bad_target_in_one_line(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream build-redirect`` reports a bad target in one line, with the error exit status."""
    write_pyproject(repo, {"target": "http://example.com"})
    monkeypatch.chdir(repo)
    assert cli.main(["build-redirect", str(tmp_path / "site")]) == cli.EXIT_ERROR
    assert capsys.readouterr().err == f'*** jetstream: [tool.jetstream.redirect] target is "http://example.com", which isn\'t {redirect.TARGET_FORM}\n'


@pytest.mark.parametrize(("text", "message"), [(None, "no pyproject.toml in "), ("not toml [", "can't parse pyproject.toml: ")], ids=["missing", "malformed"])
def test_cli_build_redirect_reports_a_bad_pyproject_in_one_line(repo: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], text: str | None, message: str) -> None:
    """A pyproject.toml that's missing or doesn't parse is one line, with the error exit status, not a traceback."""
    (repo / "pyproject.toml").unlink()
    if text is not None:
        (repo / "pyproject.toml").write_text(text)
    monkeypatch.chdir(repo)
    assert cli.main(["build-redirect", str(tmp_path / "site")]) == cli.EXIT_ERROR
    err: str = capsys.readouterr().err
    assert err.startswith(f"*** jetstream: {message}")
    assert err.count("\n") == 1
