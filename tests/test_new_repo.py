"""Tests for ``jetstream new-repo``."""

import json
import subprocess
import sys
import tomllib
from importlib.metadata import version
from pathlib import Path
from typing import Any, Final

import pytest

from jetstream import cli, new_repo, redirect, sync

ROOT: Final[Path] = Path(__file__).resolve().parent.parent
DESCRIPTION: Final[str] = 'A "quoted" description'
USAGE_ERROR: Final[int] = 2  # argparse's exit status for a usage error
TARGET: Final[str] = "https://example.com"


@pytest.fixture
def empty(tmp_path: Path) -> Path:
    """Return an empty git repo, named my-repo."""
    repo: Path = tmp_path / "my-repo"
    (repo / ".git").mkdir(parents=True)
    return repo


def pyproject_of(repo: Path) -> dict[str, Any]:
    """Return ``repo``'s parsed pyproject.toml."""
    return tomllib.loads((repo / "pyproject.toml").read_text())


@pytest.mark.parametrize("packs", [("core",), ("core", "python"), ("core", "website"), ("core", "python", "website"), ("core", "redirect"), ("core", "python", "redirect")])
def test_new_repo_passes_check(empty: Path, packs: tuple[str, ...]) -> None:
    """A new repo has every file jetstream owns, so ``jetstream check`` passes straight away."""
    new_repo.new_repo(empty, DESCRIPTION, packs, target=TARGET if "redirect" in packs else None)
    assert sync.check(empty) == []


def test_core_repo_is_not_a_package_and_pins_this_release(empty: Path) -> None:
    """A core repo pins the jetstream release that made it, and isn't a Python package."""
    new_repo.new_repo(empty, DESCRIPTION, ("core",))
    config: dict[str, Any] = pyproject_of(empty)
    assert config["project"]["name"] == "my-repo"
    assert config["project"]["description"] == DESCRIPTION
    assert config["dependency-groups"]["dev"] == ["cloudfeaster-jetstream[core]"]
    assert config["tool"]["uv"]["package"] is False
    assert config["tool"]["uv"]["sources"]["cloudfeaster-jetstream"] == {"git": "https://github.com/cloudfeaster/jetstream", "tag": f"v{version('cloudfeaster-jetstream')}"}
    assert config["tool"]["jetstream"]["packs"] == ["core"]
    assert "build-system" not in config
    assert not (empty / ".pip-audit-ignore").exists()
    assert (empty / ".trivyignore").is_file()


def test_python_repo_is_a_package(empty: Path) -> None:
    """A python repo builds a package with hatchling, and gets a .pip-audit-ignore starter."""
    new_repo.new_repo(empty, DESCRIPTION, ("python",), name="My.Repo")
    config: dict[str, Any] = pyproject_of(empty)
    assert config["build-system"]["build-backend"] == "hatchling.build"
    assert config["project"]["urls"] == {"Repository": "https://github.com/cloudfeaster/My.Repo"}
    assert config["dependency-groups"]["dev"] == ["cloudfeaster-jetstream[core,python]"]
    assert config["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"] == ["my_repo"]
    assert "package" not in config["tool"]["uv"]
    assert config["tool"]["jetstream"]["packs"] == ["core", "python"]
    assert (empty / "my_repo" / "__init__.py").read_text().startswith('"""')
    assert (empty / ".pip-audit-ignore").read_text().startswith("# ")
    assert "- [python.md](.jetstream/docs/python/python.md): Python\n" in (empty / "CONTRIBUTING.md").read_text()


def test_website_repo_is_an_astro_site_with_nothing_that_ships(empty: Path) -> None:
    """A website repo is an Astro site, deployed under its name, whose npm packages are all exact-pinned development tools, none of them jetstream's."""
    new_repo.new_repo(empty, DESCRIPTION, ("website",))
    package: dict[str, Any] = json.loads((empty / "package.json").read_text())
    assert set(package["devDependencies"]) == {"astro"}  # @astrojs/check and TypeScript are jetstream's
    assert all(pin[0].isdigit() for pin in package["devDependencies"].values())
    assert "dependencies" not in package
    config: str = (empty / "astro.config.mjs").read_text()
    assert 'base: "/my-repo"' in config
    assert 'trailingSlash: "always"' in config
    assert 'const title = "my-repo";' in (empty / "src" / "pages" / "index.astro").read_text()
    assert pyproject_of(empty)["tool"]["uv"]["package"] is False


def test_redirect_repo_sends_its_visitors_to_the_target(empty: Path, tmp_path: Path) -> None:
    """A redirect repo isn't a package, and its pyproject.toml names the target its pages send visitors to."""
    new_repo.new_repo(empty, DESCRIPTION, ("redirect",), target=TARGET)
    config: dict[str, Any] = pyproject_of(empty)
    assert config["tool"]["jetstream"] == {"packs": ["core", "redirect"], "redirect": {"target": TARGET}}
    assert config["dependency-groups"]["dev"] == ["cloudfeaster-jetstream[core,redirect]"]
    assert config["tool"]["uv"]["package"] is False
    assert (empty / ".jetstream" / "docs" / "redirect" / "redirect.md").is_file()
    assert "- [redirect.md](.jetstream/docs/redirect/redirect.md): " in (empty / "CONTRIBUTING.md").read_text()
    redirect.build(empty, tmp_path / "site")
    assert (tmp_path / "site" / "index.html").read_text() == redirect.page(TARGET)


@pytest.mark.parametrize(
    ("text", "markdown"),
    [
        ("Redirects example.ca to https://example.com", "Redirects example.ca to <https://example.com>"),
        ("See https://example.com/a_b?c=d#e.", "See <https://example.com/a_b?c=d#e>."),
        ("Docs (at http://example.com), or mail me+repo@example.co.uk!", "Docs (at <http://example.com>), or mail <me+repo@example.co.uk>!"),
        ("Already <https://example.com> and [a link](https://example.com)", "Already <https://example.com> and [a link](https://example.com)"),
        (DESCRIPTION, DESCRIPTION),
    ],
)
def test_markdown_text_wraps_bare_urls_and_email_addresses(text: str, markdown: str) -> None:
    """Each bare URL and email address goes in <>, without the punctuation after it; one already in <> or a link is left alone."""
    assert new_repo.markdown_text(text) == markdown


def test_readme_with_a_url_in_its_description_passes_mado(empty: Path) -> None:
    """A description naming a URL and an email address doesn't make the new README fail mado (MD034), and pyproject.toml keeps it as given."""
    description: str = "Redirects example.ca to https://example.com. Questions: info@example.com"
    new_repo.new_repo(empty, description, ("core",))
    assert pyproject_of(empty)["project"]["description"] == description
    result: subprocess.CompletedProcess[str] = subprocess.run(  # noqa: S603 (only the test's own arguments)
        [str(Path(sys.prefix) / "bin" / "mado"), "check", "--", "README.md"],
        cwd=empty,
        capture_output=True,
        text=True,
        check=False,
        stdin=subprocess.DEVNULL,  # mado reads stdin when it's an open pipe
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_hatchling_pin_matches_jetstreams_own() -> None:
    """A new python repo starts on the hatchling jetstream itself builds with."""
    starter: dict[str, Any] = tomllib.loads((ROOT / "src" / "jetstream" / "starters" / "python" / "pyproject.toml").read_text())
    own: dict[str, Any] = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert starter["build-system"] == own["build-system"]


def test_starters_are_filled_in() -> None:
    """Every placeholder in the starters, paths included, is filled in."""
    files: dict[str, str] = new_repo.starter_files("a-repo", DESCRIPTION, ("core", "python", "website"))
    assert "a_repo/__init__.py" in files
    assert all("$" not in path + text for path, text in files.items())
    redirect_files: dict[str, str] = new_repo.starter_files("a-repo", DESCRIPTION, ("core", "redirect"), TARGET)
    assert all("$" not in path + text for path, text in redirect_files.items())


def test_claude_md_imports_the_docs_for_working_in_the_repo() -> None:
    """CLAUDE.md imports every doc jetstream writes for the packs, except those for setting a repo up, behavioral guidelines first."""
    text: str = new_repo.claude_md(("core", "python"))
    imports: list[str] = [line.removeprefix("@") for line in text.splitlines() if line.startswith("@")]
    docs: set[str] = {path for path in sync.expected(("core", "python")).files if path.startswith(".jetstream/docs/")}
    assert set(imports) == {path for path in docs if path.rsplit("/", 1)[-1] not in new_repo.SETUP_DOCS}
    assert imports[0] == ".jetstream/docs/core/behavioral-guidelines.md"
    assert imports[-1] == ".jetstream/docs/python/python.md"


def test_new_repo_writes_nothing_into_a_repo_that_has_files(empty: Path) -> None:
    """new-repo refuses a repo that already has one of its files, and changes nothing."""
    (empty / "README.md").write_text("# mine\n")
    with pytest.raises(new_repo.NewRepoError, match=r"already has README\.md"):
        new_repo.new_repo(empty, DESCRIPTION, ("core",))
    assert sorted(path.name for path in empty.iterdir()) == [".git", "README.md"]


@pytest.mark.parametrize(
    ("description", "packs", "name", "target", "message"),
    [
        (" ", ("core",), None, None, "description can't be empty"),
        (DESCRIPTION, ("core",), "bad name", None, "isn't a valid project name"),
        (DESCRIPTION, ("core", "python"), "1st-repo", None, "can't be a Python package name"),
        (DESCRIPTION, ("core", "python"), "class", None, "can't be a Python package name"),
        (DESCRIPTION, ("core", "redirect"), None, None, "the redirect pack needs a target"),
        (DESCRIPTION, ("core",), None, TARGET, "only the redirect pack has a target"),
        (DESCRIPTION, ("core", "redirect"), None, "https://example.com/", "isn't https://"),
        (DESCRIPTION, ("core", "website", "redirect"), None, TARGET, "the website and redirect packs can't be used together"),
    ],
)
def test_new_repo_rejects_bad_inputs(empty: Path, description: str, packs: tuple[str, ...], name: str | None, target: str | None, message: str) -> None:
    """new-repo explains, in one line, why it can't start the repo."""
    with pytest.raises((new_repo.NewRepoError, sync.SyncError), match=message):
        new_repo.new_repo(empty, description, packs, name=name, target=target)
    assert [path.name for path in empty.iterdir()] == [".git"]


def test_new_repo_rejects_a_pack_without_starters(empty: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A pack can't start a repo until it has starters."""
    (tmp_path / "starters" / "core").mkdir(parents=True)
    monkeypatch.setattr(new_repo, "STARTERS", tmp_path / "starters")
    with pytest.raises(new_repo.NewRepoError, match="the website pack isn't ready for new repos yet"):
        new_repo.new_repo(empty, DESCRIPTION, ("core", "website"))
    assert [path.name for path in empty.iterdir()] == [".git"]


def test_cli_new_repo_prints_what_it_wrote_and_the_next_steps(empty: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream new-repo`` writes the repo, lists each file once, and says what's left to do."""
    monkeypatch.chdir(empty)
    assert cli.main(["new-repo", "--description", DESCRIPTION, "--pack", "python"]) == cli.EXIT_OK
    out: str = capsys.readouterr().out
    assert out.count("jetstream new-repo: wrote pyproject.toml\n") == 1
    assert "jetstream new-repo: wrote cfg4dev.sh\n" in out
    assert "source cfg4dev.sh" in out
    assert "custom property" in out


def test_cli_new_repo_starts_a_redirect_site(empty: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream new-repo --pack redirect --target <url>`` starts a redirect site, and says where the steps to put it live are."""
    monkeypatch.chdir(empty)
    assert cli.main(["new-repo", "--description", DESCRIPTION, "--pack", "redirect", "--target", TARGET]) == cli.EXIT_OK
    assert pyproject_of(empty)["tool"]["jetstream"]["redirect"] == {"target": TARGET}
    assert ".jetstream/docs/redirect/redirect.md" in capsys.readouterr().out


def test_cli_new_repo_reports_an_error(empty: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream new-repo`` reports a problem in one line, with the error exit status."""
    monkeypatch.chdir(empty)
    assert cli.main(["new-repo", "--description", " "]) == cli.EXIT_ERROR
    assert capsys.readouterr().err == "*** jetstream: the description can't be empty\n"


def test_cli_new_repo_needs_a_description() -> None:
    """``jetstream new-repo`` without ``--description`` is a usage error."""
    with pytest.raises(SystemExit) as exc_info:
        cli.main(["new-repo"])
    assert exc_info.value.code == USAGE_ERROR
