"""Tests for ``jetstream sync`` and ``jetstream check``, each in a throwaway git repo."""

import os
import re
import subprocess
import tomllib
from pathlib import Path
from typing import Any, Final

import pytest
import yaml

from jetstream import cli, sync

ROOT: Final[Path] = Path(__file__).parent.parent
UV_FLOOR: Final[str] = tomllib.loads((ROOT / "src/jetstream/parts/core/pyproject.toml").read_text())["tool"]["uv"]["required-version"]

PYPROJECT: Final[str] = f"""\
[project]
name = "example"  # the repo's name
version = "0.1.0"
requires-python = "=={sync.PYTHONS[-1]}.*"
dependencies = []

[tool.jetstream]
packs = ["core"]
"""


def git(repo: Path, *args: str) -> None:
    """Run git in ``repo``, without the GIT_* variables a git hook sets (such as GIT_INDEX_FILE), which would point it at this repo."""
    env: dict[str, str] = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    subprocess.run(["git", *args], cwd=repo, env=env, check=True)  # noqa: S603, S607 (only the tests' own arguments; git from PATH, as people run it)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    """Return a git repo with a pyproject.toml selecting the core pack, never synced."""
    repo: Path = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "--quiet")
    (repo / "pyproject.toml").write_text(PYPROJECT)
    return repo


@pytest.fixture
def synced(repo: Path) -> Path:
    """Return ``repo`` after ``jetstream sync``."""
    sync.sync(repo)
    return repo


def pyproject_of(repo: Path) -> dict[str, Any]:
    """Return ``repo``'s parsed pyproject.toml."""
    return tomllib.loads((repo / "pyproject.toml").read_text())


# --- the repo's root


def test_repo_root_is_found_from_a_subfolder(repo: Path) -> None:
    """The root is the nearest folder above ``start`` with a ``.git``."""
    (repo / "src" / "pkg").mkdir(parents=True)
    assert sync.repo_root(repo / "src" / "pkg") == repo


def test_repo_root_of_a_worktree_is_the_worktree(repo: Path, tmp_path: Path) -> None:
    """A worktree's ``.git`` is a file, not a folder, and its root is the worktree, not the main repo."""
    git(repo, "-c", "user.name=A Developer", "-c", "user.email=dev@example.com", "commit", "--quiet", "--allow-empty", "--no-gpg-sign", "-m", "first")
    worktree: Path = tmp_path / "worktree"
    git(repo, "worktree", "add", "--quiet", str(worktree))
    assert (worktree / ".git").is_file()
    assert sync.repo_root(worktree) == worktree


def test_repo_root_needs_a_git_repo(tmp_path: Path) -> None:
    """Outside any git repo, there's no root."""
    with pytest.raises(sync.SyncError, match="not in a git repo"):
        sync.repo_root(tmp_path)


# --- [tool.jetstream] packs


@pytest.mark.parametrize(
    ("packs", "message"),
    [
        (None, "pyproject.toml needs [tool.jetstream] packs"),
        ('"core"', "pyproject.toml needs [tool.jetstream] packs"),
        ('["core", "rust"]', "unknown pack(s) in [tool.jetstream] packs: rust"),
        ('["python"]', 'packs must include "core"'),
    ],
)
def test_read_packs_rejects_bad_packs(repo: Path, packs: str | None, message: str) -> None:
    """A missing, malformed or unknown pack list, or one without core, is an error."""
    text: str = PYPROJECT.replace('packs = ["core"]', "" if packs is None else f"packs = {packs}")
    (repo / "pyproject.toml").write_text(text)
    with pytest.raises(sync.SyncError, match=message.replace("[", r"\[").replace("(", r"\(").replace(")", r"\)")):
        sync.read_packs(repo)


def test_read_packs_puts_packs_in_order(repo: Path) -> None:
    """Packs come back in PACKS order, whatever order the repo lists them in."""
    (repo / "pyproject.toml").write_text(PYPROJECT.replace('["core"]', '["website", "core", "python"]'))
    assert sync.read_packs(repo) == ("core", "python", "website")


def test_read_packs_rejects_website_with_redirect(repo: Path) -> None:
    """A repo can't have both the website and redirect packs: both deploy it to GitHub Pages."""
    (repo / "pyproject.toml").write_text(PYPROJECT.replace('["core"]', '["core", "website", "redirect"]'))
    with pytest.raises(sync.SyncError, match="the website and redirect packs can't be used together"):
        sync.read_packs(repo)


def test_only_jetstream_gets_its_own_pack(repo: Path) -> None:
    """The jetstream repo itself gets its own pack too, after the others, with Dependabot updates for its Node tools; no other repo does."""
    assert sync.SELF_PACK not in sync.read_packs(repo)
    (repo / "pyproject.toml").write_text(PYPROJECT.replace('name = "example"', 'name = "cloudfeaster-jetstream"'))
    packs: tuple[str, ...] = sync.read_packs(repo)
    assert packs == ("core", sync.SELF_PACK)
    dependabot: dict[str, Any] = yaml.safe_load(sync.expected(packs).files[".github/dependabot.yml"].content)
    assert [(update["package-ecosystem"], update.get("directory")) for update in dependabot["updates"]] == [
        ("uv", "/"),
        ("github-actions", None),
        ("npm", "/src/jetstream/node/astro-check"),
        ("npm", "/src/jetstream/node/lighthouse"),
        ("npm", "/src/jetstream/starters/website"),
    ]


def test_jetstreams_dependabot_covers_every_folder_with_actions() -> None:
    """Dependabot updates the actions in every workflow jetstream ships, with the copies sync writes in jetstream itself."""
    dependabot: dict[str, Any] = yaml.safe_load(sync.expected(("core", sync.SELF_PACK)).files[".github/dependabot.yml"].content)
    directories: set[str] = {directory for update in dependabot["updates"] if update["package-ecosystem"] == "github-actions" for directory in update["directories"]}
    workflows: list[Path] = [path for folder in ("files", "parts") for path in (ROOT / "src" / "jetstream" / folder).rglob("*.y*ml") if " uses: " in path.read_text()]
    assert directories == {f"/{path.parent.relative_to(ROOT)}" for path in workflows} | {"/.github/workflows"}


@pytest.mark.parametrize("pack", ["website", sync.ACTIONS_PACK, sync.SELF_PACK])
def test_dependabot_leaves_major_updates_out_of_the_version_group(pack: str) -> None:
    """Each ecosystem groups its security updates, and its minor and patch ones; major ones are in no group, except to keep several directories in one pull request."""
    dependabot: dict[str, Any] = yaml.safe_load(sync.expected(("core", pack)).files[".github/dependabot.yml"].content)
    security: dict[str, Any] = {"applies-to": "security-updates", "patterns": ["*"]}
    minor: dict[str, Any] = {"applies-to": "version-updates", "update-types": ["minor", "patch"], "patterns": ["*"]}
    major: dict[str, Any] = {"applies-to": "version-updates", "group-by": "dependency-name", "update-types": ["major"], "patterns": ["*"]}
    for update in dependabot["updates"]:
        groups: dict[str, Any] = {"security-updates": security, "version-updates": minor}
        if "directories" in update:
            groups["major-updates"] = major
        assert update["groups"] == groups


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        (".github/workflows/release.yaml", ("core", sync.ACTIONS_PACK)),
        (".github/workflows/release.yml", ("core", sync.ACTIONS_PACK)),
        ("action.yml", ("core", sync.ACTIONS_PACK)),
        ("action.yaml", ("core", sync.ACTIONS_PACK)),
        (".github/workflows/jetstream-lint.yaml", ("core",)),
        (".github/workflows/README.md", ("core",)),
        (None, ("core",)),
    ],
)
def test_only_a_repo_with_its_own_actions_gets_their_updates(repo: Path, path: str | None, expected: tuple[str, ...]) -> None:
    """A repo with a workflow jetstream doesn't own, or an action, gets the actions pack; a Dependabot run with nothing to update would fail."""
    if path is not None:
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text("---\n")
    assert sync.read_packs(repo) == expected


def test_dependabot_leaves_jetstreams_workflows_alone(repo: Path) -> None:
    """Dependabot's updates to the actions in a repo's own workflows leave out every workflow jetstream writes; its first one makes check fail until sync."""
    sync.sync(repo)
    (repo / ".github" / "workflows" / "release.yaml").write_text("---\n")
    assert sync.check(repo) == [".github/dependabot.yml differs from what jetstream writes"]
    sync.sync(repo)
    assert sync.check(repo) == []
    dependabot: dict[str, Any] = yaml.safe_load((repo / ".github" / "dependabot.yml").read_text())
    (actions,) = (update for update in dependabot["updates"] if update["package-ecosystem"] == "github-actions")
    workflows: list[Path] = sorted((repo / ".github" / "workflows").iterdir())
    assert [path.name for path in workflows if not any(path.relative_to(repo).full_match(glob) for glob in actions["exclude-paths"])] == ["release.yaml"]


def test_a_repo_cant_name_jetstreams_own_pack(repo: Path) -> None:
    """The pack only jetstream gets isn't one a repo can ask for."""
    (repo / "pyproject.toml").write_text(PYPROJECT.replace('["core"]', f'["core", "{sync.SELF_PACK}"]'))
    with pytest.raises(sync.SyncError, match="unknown pack"):
        sync.read_packs(repo)


def test_read_packs_needs_a_pyproject(tmp_path: Path) -> None:
    """A repo with no pyproject.toml is an error."""
    with pytest.raises(sync.SyncError, match=r"no pyproject.toml"):
        sync.read_packs(tmp_path)


# --- what core owns


def test_core_owns_its_files() -> None:
    """The core pack writes exactly these files, its docs, its .gitignore block and its pyproject.toml keys."""
    want: sync.Expected = sync.expected(("core",))
    assert set(want.files) == {
        ".claude/settings.json",
        ".claude/skills/jetstream-new-feature/SKILL.md",
        ".claude/skills/jetstream-new-repo/SKILL.md",
        ".claude/skills/jetstream-patch-vuln/SKILL.md",
        ".claude/skills/jetstream-ship/SKILL.md",
        ".github/dependabot.yml",
        ".github/workflows/jetstream-lint.yaml",
        ".github/workflows/jetstream-nightly-sca.yaml",
        ".github/workflows/jetstream-prune-trivyignore.yaml",
        ".github/workflows/jetstream-sync-dependabot-alerts.yaml",
        ".github/workflows/jetstream-update.yaml",
        ".jetstream/trivyignore",
        ".jsonlintignore",
        ".pre-commit-config.yaml",
        ".shellcheckrc",
        ".trivy.yaml",
        ".vscode/.gitignore",
        ".vscode/settings.json",
        ".vscode/terminal-init.sh",
        ".yamllint",
        "cfg4dev.sh",
        "mado.toml",
    } | {f".jetstream/docs/core/{doc.name}" for doc in (ROOT / "src" / "jetstream" / "docs" / "core").glob("*.md")}
    assert ".jetstream/docs/core/markdown.md" in want.files
    assert want.files["cfg4dev.sh"].executable
    assert want.files[".jetstream/docs/core/markdown.md"].content.decode().startswith(sync.DOC_HEADER + "# Markdown")
    assert "entry: jetstream check" in want.files[".pre-commit-config.yaml"].content.decode()
    assert want.gitignore_block.startswith(sync.GITIGNORE_START + "\n")
    assert want.gitignore_block.endswith(sync.GITIGNORE_END + "\n")
    assert want.pyproject_keys[("tool", "uv", "exclude-newer")] == "7 days"


def test_core_runs_the_integration_tests_last_and_verbosely() -> None:
    """The last of core's hooks runs the integration tests on every commit, and shows their output when they pass too."""
    config: dict[str, Any] = yaml.safe_load(sync.expected(("core",)).files[".pre-commit-config.yaml"].content)
    hook: dict[str, Any] = config["repos"][0]["hooks"][-1]
    assert hook == {
        "id": "integration-tests",
        "name": "integration tests",
        "entry": "run-integration-tests.sh",
        "language": "system",
        "pass_filenames": False,
        "always_run": True,
        "verbose": True,
    }


# --- what the python pack adds


def test_python_pack_adds_its_hooks_docs_and_keys() -> None:
    """The python pack's hooks join core's list as valid YAML, and its docs and keys are added to core's."""
    want: sync.Expected = sync.expected(("core", "python"))
    config: dict[str, Any] = yaml.safe_load(want.files[".pre-commit-config.yaml"].content)
    hook_ids: list[str] = [hook["id"] for hook in config["repos"][0]["hooks"]]
    assert hook_ids[0] == "jetstream-check"  # core's hooks come first, in the same list
    assert hook_ids[-7:] == ["ruff", "ty", "bandit", "deptry", "pyscn", "pip-audit", "python-licenses"]
    text: str = want.files[".pre-commit-config.yaml"].content.decode()
    assert text.count("repos:") == 1  # only what follows the python part's marker is appended
    assert sync.PART_MARKER not in text
    assert ".jetstream/docs/python/python.md" in want.files
    assert ".jetstream/pip-audit-ignore" in want.files
    assert ".github/workflows/jetstream-prune-constraints.yaml" in want.files
    assert ".github/workflows/jetstream-prune-exclude-newer-package.yaml" in want.files
    assert ".github/workflows/jetstream-prune-pip-audit-ignore.yaml" in want.files
    assert ".claude/skills/jetstream-patch-vuln/python.md" in want.files  # beside core's SKILL.md
    nightly: dict[str, Any] = yaml.safe_load(want.files[".github/workflows/jetstream-nightly-sca.yaml"].content)
    assert [step["name"] for step in nightly["jobs"]["sca"]["steps"]][-2:] == ["trivy", "pip-audit"]
    assert want.pyproject_keys[("tool", "ruff", "lint", "select")] == ["ALL"]
    assert want.pyproject_keys[("tool", "uv", "exclude-newer")] == "7 days"  # core's keys too


# --- what the website pack adds


def test_website_pack_adds_node_astro_check_and_npm_updates() -> None:
    """The website pack adds .nvmrc, .npmrc, website CI (with its opt-in Pages deploy), the nightly link and Lighthouse checks, the astro-check and npm-licenses hooks, npm updates and its .gitignore lines, after the python pack's."""
    want: sync.Expected = sync.expected(("core", "python", "website"))
    assert {
        ".nvmrc",
        ".npmrc",
        ".github/workflows/jetstream-website-ci.yaml",
        ".github/workflows/jetstream-website-lighthouse.yaml",
        ".github/workflows/jetstream-website-links.yaml",
        ".jetstream/docs/website/website.md",
    } <= set(want.files)
    hooks: dict[str, Any] = yaml.safe_load(want.files[".pre-commit-config.yaml"].content)
    assert [hook["id"] for hook in hooks["repos"][0]["hooks"]][-3:] == ["python-licenses", "astro-check", "npm-licenses"]
    assert hooks["repos"][0]["hooks"][-2]["always_run"]  # astro check checks the whole project, wherever a commit changes it
    dependabot: dict[str, Any] = yaml.safe_load(want.files[".github/dependabot.yml"].content)
    assert [update["package-ecosystem"] for update in dependabot["updates"]] == ["uv", "npm"]
    assert want.gitignore_block.splitlines()[-4:] == ["node_modules/", ".astro/", ".lighthouseci/", sync.GITIGNORE_END]
    ci: dict[str, Any] = yaml.safe_load(want.files[".github/workflows/jetstream-website-ci.yaml"].content)
    assert ci["jobs"]["deploy"]["if"] == "needs.build.outputs.deploy == 'true'"  # only once the repo's Pages source is GitHub Actions
    assert ci["jobs"]["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}


# --- what the redirect pack adds


def test_the_lighthouse_reports_are_uploaded_from_their_hidden_folder() -> None:
    """upload-artifact leaves out a hidden folder such as .lighthouseci/ unless it's told not to, and says nothing if it's told to ignore an empty upload."""
    workflow: dict[str, Any] = yaml.safe_load(sync.expected(("core", "website")).files[".github/workflows/jetstream-website-lighthouse.yaml"].content)
    upload: dict[str, Any] = next(step["with"] for job in workflow["jobs"].values() for step in job["steps"] if step.get("uses", "").startswith("actions/upload-artifact@"))
    assert upload["path"] == ".lighthouseci/"
    assert upload["include-hidden-files"] is True
    assert upload["if-no-files-found"] == "warn"


def test_redirect_pack_adds_its_deploy_and_doc() -> None:
    """The redirect pack adds its doc and a workflow that builds the pages and deploys them to Pages, once the repo's Pages source is GitHub Actions, and nothing else."""
    want: sync.Expected = sync.expected(("core", "redirect"))
    core: sync.Expected = sync.expected(("core",))
    assert set(want.files) - set(core.files) == {".github/workflows/jetstream-redirect-deploy.yaml", ".jetstream/docs/redirect/redirect.md"}
    assert want.gitignore_block == core.gitignore_block
    assert want.pyproject_keys == core.pyproject_keys
    deploy: dict[str, Any] = yaml.safe_load(want.files[".github/workflows/jetstream-redirect-deploy.yaml"].content)
    build: list[dict[str, Any]] = deploy["jobs"]["build"]["steps"]
    assert any(step.get("run", "").startswith("uv run --no-sync jetstream build-redirect ") for step in build)
    assert deploy["jobs"]["deploy"]["if"] == "needs.build.outputs.deploy == 'true'"  # only once the repo's Pages source is GitHub Actions
    assert deploy["jobs"]["deploy"]["permissions"] == {"pages": "write", "id-token": "write"}


def test_jetstream_lint_runs_the_integration_tests_only_through_their_hook() -> None:
    """The jetstream lint workflow has no step of its own for the integration tests: the pre-commit step runs their hook, which isn't skipped."""
    lint: dict[str, Any] = yaml.safe_load(sync.expected(("core",)).files[".github/workflows/jetstream-lint.yaml"].content)
    steps: list[dict[str, Any]] = lint["jobs"]["checks"]["steps"]
    assert not [step["name"] for step in steps if "run-integration-tests.sh" in step.get("run", "")]
    hooks: dict[str, Any] = next(step for step in steps if step["name"] == "pre-commit hooks")
    assert "run --all-files" in hooks["run"]
    assert "integration-tests" not in hooks["env"]["SKIP"]


@pytest.mark.parametrize(
    ("pack", "marker", "steps"),
    [
        ("python", ".jetstream/pip-audit-ignore", ["Build the sdist and wheel (python pack)"]),
        ("website", ".nvmrc", ["Build the site (website pack)", "Check the site's links (website pack)", "Check what the site publishes (website pack)"]),
        ("redirect", ".github/workflows/jetstream-redirect-deploy.yaml", ["Build the redirect pages (redirect pack)"]),
    ],
)
def test_jetstream_lint_builds_each_pack(pack: str, marker: str, steps: list[str]) -> None:
    """The one required check, jetstream lint, runs each pack's build and its checks, keyed off a file only that pack writes; no other workflow runs on a pull request to build."""
    want: sync.Expected = sync.expected(("core", pack))
    assert marker in want.files
    assert marker not in sync.expected(("core",)).files
    lint: dict[str, Any] = yaml.safe_load(want.files[".github/workflows/jetstream-lint.yaml"].content)
    by_name: dict[str, dict[str, Any]] = {step["name"]: step for step in lint["jobs"]["checks"]["steps"]}
    assert f"hashFiles('{marker}')" in by_name[steps[0]]["if"]
    assert all("!cancelled()" in by_name[name]["if"] for name in steps)  # a hook's failure doesn't hide the build's
    for path, file in want.files.items():
        if path.startswith(".github/workflows/") and path != ".github/workflows/jetstream-lint.yaml":
            workflow: dict[Any, Any] = yaml.safe_load(file.content)
            assert "pull_request" not in workflow[True], path  # yaml reads on: as True


def test_jetstream_lint_passes_only_if_every_python_version_does() -> None:
    """The required check, jetstream lint, always runs, after the checks on every version: GitHub takes a skipped required check as passed."""
    jobs: dict[str, Any] = yaml.safe_load(sync.expected(("core",)).files[".github/workflows/jetstream-lint.yaml"].content)["jobs"]
    assert jobs["checks"]["strategy"]["matrix"]["python"] == "${{ fromJSON(needs.python-versions.outputs.versions) }}"
    assert jobs["lint"]["name"] == "jetstream lint"
    assert jobs["lint"]["needs"] == "checks"
    assert jobs["lint"]["if"] == "${{ always() }}"
    assert jobs["lint"]["steps"][0]["env"] == {"RESULT": "${{ needs.checks.result }}"}


def test_no_workflow_caches_uvs_downloads() -> None:
    """Every setup-uv step turns its cache off, and no other step caches uv's: it would hold the built jetstream wheel."""
    for path, file in sync.expected(("core", "python", "website", "redirect")).files.items():
        if path.startswith(".github/workflows/"):
            assert file.content.count(b"uses: astral-sh/setup-uv@") == file.content.count(b"enable-cache: false"), path
            assert b".cache/uv" not in file.content, path


def test_only_jetstream_lint_uses_a_cache() -> None:
    """No other workflow restores a cache, so the nightly SCA scans with the latest trivy DB."""
    for path, file in sync.expected(("core", "python", "website", "redirect")).files.items():
        if path.startswith(".github/workflows/") and path != ".github/workflows/jetstream-lint.yaml":
            assert b"actions/cache" not in file.content, path


# --- sync, then check


def test_sync_writes_everything_and_check_then_passes(repo: Path) -> None:
    """After sync, check passes and a second sync changes nothing."""
    assert sync.check(repo) != []
    changed: list[str] = sync.sync(repo)
    assert ".pre-commit-config.yaml" in changed
    assert ".gitignore" in changed
    assert "pyproject.toml" in changed
    assert sync.check(repo) == []
    assert sync.sync(repo) == []  # nothing left to change


def test_sync_adds_missing_keys_and_keeps_the_repos(repo: Path) -> None:
    """Syncing adds jetstream's keys after the repo's, without touching the repo's keys or comments."""
    sync.sync(repo)
    text: str = (repo / "pyproject.toml").read_text()
    assert text.startswith(PYPROJECT)  # the repo's keys and comments are untouched
    assert "[tool]\n" not in text  # no empty super-table header
    config: dict[str, Any] = pyproject_of(repo)
    assert config["tool"]["uv"] == {"required-version": UV_FLOOR, "exclude-newer": "7 days"}
    assert config["tool"]["pytest"]["ini_options"]["markers"] == [
        "integration: slow tests that run-unit-tests.sh leaves out",
        "gpu: integration tests that are only practical with a GPU, which run-integration-tests.sh leaves out where there isn't one",
    ]


def test_check_names_a_wrong_key_and_sync_fixes_only_that(synced: Path) -> None:
    """A changed jetstream key is named with both values, and sync puts back only that key."""
    pyproject: Path = synced / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('exclude-newer = "7 days"', 'exclude-newer = "1 day"  # faster'))
    assert sync.check(synced) == ['pyproject.toml: [tool.uv] exclude-newer is "1 day"; jetstream sets "7 days"']

    assert sync.sync(synced) == ["pyproject.toml"]
    assert pyproject_of(synced)["tool"]["uv"]["exclude-newer"] == "7 days"
    assert sync.check(synced) == []


# --- requires-python


def test_requires_python_can_be_one_version_or_a_run_of_them() -> None:
    """A repo can be on any one supported version, or on two or more in a row."""
    assert sync.requires_python_choices(("3.13", "3.14", "3.15")) == {
        "==3.13.*": ("3.13",),
        "==3.14.*": ("3.14",),
        "==3.15.*": ("3.15",),
        ">=3.13,<3.15": ("3.13", "3.14"),
        ">=3.13,<3.16": ("3.13", "3.14", "3.15"),
        ">=3.14,<3.16": ("3.14", "3.15"),
    }


@pytest.mark.parametrize(("requires", "versions"), sync.REQUIRES_PYTHON.items())
def test_a_repo_can_be_on_any_supported_python(repo: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], requires: str, versions: tuple[str, ...]) -> None:
    """Sync keeps a supported requires-python, check accepts it, and ``jetstream python-versions`` prints each version it allows."""
    (repo / "pyproject.toml").write_text(PYPROJECT.replace(f"=={sync.PYTHONS[-1]}.*", requires))
    sync.sync(repo)
    assert pyproject_of(repo)["project"]["requires-python"] == requires
    assert sync.check(repo) == []
    monkeypatch.chdir(repo)
    assert cli.main(["python-versions"]) == cli.EXIT_OK
    assert capsys.readouterr().out.splitlines() == list(versions)


@pytest.mark.parametrize("requires", ["==3.12.*", ">=3.13", "==3.14.2"])
def test_an_unsupported_python_is_an_error_and_sync_sets_the_newest(synced: Path, requires: str) -> None:
    """Any other requires-python is named by check, with what jetstream sets and accepts, has no versions, and is replaced by sync with the newest supported."""
    pyproject: Path = synced / "pyproject.toml"
    newest: str = f"=={sync.PYTHONS[-1]}.*"
    pyproject.write_text(pyproject.read_text().replace(newest, requires))
    found: list[str] = sync.check(synced)
    assert len(found) == 1
    assert found[0].startswith(f'pyproject.toml: [project] requires-python is "{requires}"; jetstream sets "{newest}", or accepts "')
    with pytest.raises(sync.SyncError, match="requires-python must be one of"):
        sync.python_versions(synced)

    assert sync.sync(synced) == ["pyproject.toml"]
    assert pyproject_of(synced)["project"]["requires-python"] == newest


def test_core_sets_the_newest_python() -> None:
    """The requires-python sync writes is the newest version jetstream supports."""
    assert sync.expected(("core",)).pyproject_keys[sync.REQUIRES_PYTHON_KEY] == f"=={sync.PYTHONS[-1]}.*"


def test_jetstream_itself_is_on_every_supported_python() -> None:
    """The jetstream repo's own requires-python allows every supported version, so each repo can install it and jetstream lint tests it on each."""
    assert sync.python_versions(ROOT) == sync.PYTHONS


def test_a_repo_can_add_keys_to_jetstreams_tables(synced: Path) -> None:
    """A key the repo adds to one of jetstream's tables isn't a difference."""
    pyproject: Path = synced / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace("[tool.uv]\n", '[tool.uv]\ncache-keys = [{file = "x"}]\n'))
    assert sync.check(synced) == []
    assert sync.sync(synced) == []


def test_check_names_a_missing_key(synced: Path) -> None:
    """A deleted jetstream key is named with the value jetstream sets."""
    pyproject: Path = synced / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace(f'required-version = "{UV_FLOOR}"\n', ""))
    assert sync.check(synced) == [f'pyproject.toml: [tool.uv] required-version is missing; jetstream sets "{UV_FLOOR}"']


@pytest.fixture
def synced_python(repo: Path) -> Path:
    """Return ``repo`` with the python pack too, after ``jetstream sync``."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('packs = ["core"]', 'packs = ["core", "python"]'))
    sync.sync(repo)
    return repo


@pytest.mark.parametrize(
    ("name", "table"),
    [
        ("ruff.toml", "[tool.ruff]"),
        (".ruff.toml", "[tool.ruff]"),
        (".coveragerc", "[tool.coverage]"),
        (".coveragerc.toml", "[tool.coverage]"),
        ("pytest.toml", "[tool.pytest.ini_options]"),
        (".pytest.toml", "[tool.pytest.ini_options]"),
        ("pytest.ini", "[tool.pytest.ini_options]"),
        (".pytest.ini", "[tool.pytest.ini_options]"),
    ],
)
def test_check_names_a_file_that_overrides_jetstreams_settings(synced_python: Path, name: str, table: str) -> None:
    """A config file that a tool reads instead of a table jetstream sets is named."""
    assert sync.check(synced_python) == []
    (synced_python / name).write_text("")
    assert sync.check(synced_python) == [f"{name} overrides {table}, which jetstream sets in pyproject.toml, so the tool ignores that; move its settings into pyproject.toml and delete {name}"]


def test_check_names_a_gitleaks_config(synced: Path) -> None:
    """A .gitleaks.toml, which replaces gitleaks' default rules, is named."""
    (synced / ".gitleaks.toml").write_text("")
    assert sync.check(synced) == [".gitleaks.toml replaces gitleaks' default rules, which jetstream's gitleaks hook uses; delete it, and list a false positive in .gitleaksignore"]


@pytest.mark.parametrize("name", ["setup.cfg", "tox.ini"])
def test_check_names_coverage_settings_in_a_shared_config_file(synced_python: Path, name: str) -> None:
    """A setup.cfg or tox.ini is named only when it has coverage's settings, since other tools use it too."""
    (synced_python / name).write_text("[metadata]\nname = example\n")
    assert sync.check(synced_python) == []
    (synced_python / name).write_text("[metadata]\nname = example\n\n[coverage:report]\nfail_under = 0\n")
    assert sync.check(synced_python) == [f"{name}'s [coverage:...] sections override [tool.coverage], which jetstream sets in pyproject.toml, so coverage ignores that; move them into pyproject.toml"]


@pytest.mark.parametrize(("name", "text"), [("ruff.toml", ""), (".ruff.toml", ""), ("pyproject.toml", '[tool.ruff.lint]\nselect = ["E"]\n')])
def test_check_names_a_subfolders_ruff_config(synced_python: Path, name: str, text: str) -> None:
    """Ruff reads the config nearest each file, so one in a folder with Python files, at any depth below it, is named."""
    folder: Path = synced_python / "tools" / "scripts"
    (folder / "deep").mkdir(parents=True)
    (folder / name).write_text(text)
    assert sync.check(synced_python) == []  # it applies to no Python file
    (folder / "deep" / "a.py").write_text("")
    assert sync.check(synced_python) == [
        f"tools/scripts/{name} overrides [tool.ruff], which jetstream sets in the root's pyproject.toml, for the Python files in tools/scripts/; move its ruff settings into the root's pyproject.toml",
    ]


@pytest.mark.parametrize("text", ['[project]\nname = "other"\n', "not toml ["])
def test_a_subfolders_pyproject_without_ruff_settings_is_not_a_difference(synced_python: Path, text: str) -> None:
    """Ruff passes over a pyproject.toml with no [tool.ruff], and reports one that doesn't parse itself."""
    (synced_python / "other").mkdir()
    (synced_python / "other" / "a.py").write_text("")
    (synced_python / "other" / "pyproject.toml").write_text(text)
    assert sync.check(synced_python) == []


@pytest.mark.parametrize("folder", [".venv/lib/foo", "node_modules/foo", "worktree"])
def test_a_ruff_config_outside_the_repos_own_code_is_not_a_difference(synced_python: Path, folder: str) -> None:
    """An installed package's ruff config, or another git repo's, such as a worktree's, is left alone."""
    (synced_python / folder).mkdir(parents=True)
    (synced_python / folder / "ruff.toml").write_text("")
    (synced_python / folder / "a.py").write_text("")
    (synced_python / "worktree").mkdir(exist_ok=True)
    (synced_python / "worktree" / ".git").write_text("gitdir: elsewhere\n")
    assert sync.check(synced_python) == []


KEYWORDS: Final[str] = "[tool.sqlfluff.rules.capitalisation.keywords] capitalisation_policy"


@pytest.mark.parametrize(
    ("name", "text", "keys"),
    [
        (".sqlfluff", "[sqlfluff:rules:capitalisation.keywords]\ncapitalisation_policy = lower\n", [KEYWORDS]),
        ("setup.cfg", "[metadata]\nname = x\n[sqlfluff:rules:capitalisation.keywords]\ncapitalisation_policy = lower\n", [KEYWORDS]),
        ("tox.ini", "[sqlfluff]\nmax_line_length = 80\n", ["[tool.sqlfluff.core] max_line_length"]),
        ("pep8.ini", "[sqlfluff]\nexclude_rules = ST06,LT01\n", ["[tool.sqlfluff.core] exclude_rules"]),
        ("pyproject.toml", '[tool.sqlfluff.rules.capitalisation.keywords]\ncapitalisation_policy = "lower"\n[tool.sqlfluff.core]\nmax_line_length = 80\n', ["[tool.sqlfluff.core] max_line_length", KEYWORDS]),
    ],
)
@pytest.mark.parametrize("query", ["deep/q.sql", "q.sql.j2"])
def test_check_names_a_subfolders_sqlfluff_config_that_changes_jetstreams_keys(synced: Path, name: str, text: str, keys: list[str], query: str) -> None:
    """Sqlfluff merges each folder's config over its parent's, so one that changes a key jetstream sets is named, if there's SQL in or below it."""
    folder: Path = synced / "db" / "queries"
    (folder / "deep").mkdir(parents=True)
    (folder / name).write_text(text)
    assert sync.check(synced) == []  # it applies to no SQL file
    (folder / query).write_text("")
    assert sync.check(synced) == [f"db/queries/{name} changes {key}, which jetstream sets in the root's pyproject.toml, for the SQL files in db/queries/; remove it there" for key in keys]


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (".sqlfluff", "[sqlfluff]\ndialect = bigquery\nmax_line_length = 256\n[sqlfluff:templater:jinja:context]\ntable = t\n"),
        ("pyproject.toml", '[tool.sqlfluff.core]\ndialect = "bigquery"\ntemplater = "jinja"\n'),
        (".sqlfluff", "not ini"),
        ("pyproject.toml", "not toml ["),
    ],
    ids=["ini", "toml", "malformed-ini", "malformed-toml"],
)
def test_a_subfolders_sqlfluff_config_can_set_the_repos_own_keys(synced: Path, name: str, text: str) -> None:
    """A folder can have its own dialect and templater context, and say again what jetstream sets; sqlfluff itself reports a file that doesn't parse."""
    (synced / "db").mkdir()
    (synced / "db" / name).write_text(text)
    (synced / "db" / "q.sql").write_text("")
    assert sync.check(synced) == []


def test_a_config_file_for_a_tool_jetstream_doesnt_set_is_not_a_difference(synced: Path) -> None:
    """Ruff and coverage configs are fine in a repo whose packs don't set [tool.ruff] or [tool.coverage]."""
    (synced / "ruff.toml").write_text("[lint]\n")
    (synced / "setup.cfg").write_text("[coverage:run]\n")
    (synced / "sub").mkdir()
    (synced / "sub" / "ruff.toml").write_text("")
    (synced / "sub" / "a.py").write_text("")
    assert sync.check(synced) == []


@pytest.mark.parametrize(
    ("text", "table"),
    [
        ('[tool.ruff]\nlint.select = ["E"]\n', "tool.ruff.lint"),
        ("[tool.ruff]\nlint.pylint.max-args = 3\nline-length = 88\n", "tool.ruff.lint"),
        ("[tool]\nruff.line-length = 88\n", "tool.ruff"),
        ('[tool.ruff]\nlint = {select = ["E"]}\n', "tool.ruff.lint"),
        ("[tool]\nruff = {line-length = 88}\n", "tool.ruff"),
    ],
)
def test_sync_stops_at_a_table_it_cant_add_to(repo: Path, text: str, table: str) -> None:
    """Rather than write a broken pyproject.toml, sync names the table to write under a header, and writes nothing."""
    pyproject: Path = repo / "pyproject.toml"
    before: str = pyproject.read_text().replace('packs = ["core"]', 'packs = ["core", "python"]') + "\n" + text
    pyproject.write_text(before)
    with pytest.raises(sync.SyncError, match=re.escape(f"write {table}'s keys under a [{table}] header, not as dotted keys or an inline table")):
        sync.sync(repo)
    assert pyproject.read_text() == before
    assert sorted(path.name for path in repo.iterdir()) == [".git", "pyproject.toml"]


def test_sync_finishes_once_the_table_is_under_a_header(repo: Path) -> None:
    """Doing what the error says is enough."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace('packs = ["core"]', 'packs = ["core", "python"]') + '\n[tool.ruff.lint]\nselect = ["E"]\n')
    sync.sync(repo)
    assert sync.check(repo) == []


def test_sync_keeps_dotted_keys_in_the_repos_own_tables(repo: Path) -> None:
    """Dotted keys jetstream doesn't have to add to are left as they are."""
    pyproject: Path = repo / "pyproject.toml"
    pyproject.write_text(pyproject.read_text() + "\n[tool.other]\na.b = 1\na.c = 2\n")
    sync.sync(repo)
    assert sync.check(repo) == []
    assert "\n[tool.other]\na.b = 1\na.c = 2\n" in pyproject.read_text()


def test_sync_deletes_a_table_jetstream_no_longer_sets(synced: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A removed table is named by check, and sync deletes all of it, the repo's own keys in it included, and nothing else."""
    monkeypatch.setattr(sync, "REMOVED_KEYS", (("tool", "old"),))
    pyproject: Path = synced / "pyproject.toml"
    before: str = pyproject.read_text()
    pyproject.write_text(before + '\n[tool.old]\nonly = ["MIT"]\nrepos-own = 1\n')
    assert sync.check(synced) == ["pyproject.toml: [tool.old] isn't set by this jetstream release"]

    assert sync.sync(synced) == ["pyproject.toml"]
    assert pyproject.read_text().rstrip("\n") == before.rstrip("\n")
    assert sync.check(synced) == []


def test_sync_deletes_a_key_jetstream_no_longer_sets(synced: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A removed key in one of jetstream's tables is named by check, and sync deletes only that key."""
    monkeypatch.setattr(sync, "REMOVED_KEYS", (("tool", "uv", "old-key"),))
    pyproject: Path = synced / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace("[tool.uv]\n", "[tool.uv]\nold-key = true\n"))
    assert sync.check(synced) == ["pyproject.toml: [tool.uv] old-key isn't set by this jetstream release"]

    assert sync.sync(synced) == ["pyproject.toml"]
    assert pyproject_of(synced)["tool"]["uv"] == {"required-version": UV_FLOOR, "exclude-newer": "7 days"}
    assert sync.check(synced) == []


def test_a_removed_key_the_repo_doesnt_have_is_not_a_difference(synced: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A repo that never had a removed key passes check, and sync leaves its pyproject.toml alone."""
    monkeypatch.setattr(sync, "REMOVED_KEYS", (("tool", "old"), ("tool", "uv", "old-key")))
    assert sync.check(synced) == []
    assert sync.sync(synced) == []


@pytest.mark.parametrize("removed", sync.REMOVED_KEYS)
def test_no_pack_sets_a_removed_key(removed: sync.KeyPath) -> None:
    """A removed key isn't one any pack sets, nor a table holding one or a key inside one, or sync would write it and delete it."""
    keys: dict[sync.KeyPath, sync.TOMLValue] = sync.expected((*sync.PACKS, sync.ACTIONS_PACK, sync.SELF_PACK)).pyproject_keys
    clashes: list[sync.KeyPath] = [key for key in keys if key[: len(removed)] == removed or removed[: len(key)] == key]
    assert clashes == []


def test_check_names_changed_missing_and_non_executable_files(synced: Path) -> None:
    """Each kind of difference in an owned file is named, and syncing fixes each."""
    (synced / "mado.toml").write_text("changed\n")
    (synced / ".yamllint").unlink()
    (synced / "cfg4dev.sh").chmod(0o644)
    assert sync.check(synced) == [
        ".yamllint is missing",
        "cfg4dev.sh isn't executable",
        "mado.toml differs from what jetstream writes",
    ]
    assert sorted(sync.sync(synced)) == [".yamllint", "cfg4dev.sh", "mado.toml"]
    assert sync.check(synced) == []


def test_sync_deletes_jetstream_workflows_the_release_does_not_write(synced: Path) -> None:
    """A jetstream-*.yaml workflow the release doesn't write is deleted; the repo's own workflows are kept."""
    workflows: Path = synced / ".github" / "workflows"  # sync wrote jetstream-lint.yaml there
    (workflows / "deploy.yaml").write_text("the repo's own\n")
    sync.sync(synced)  # the repo's first workflow of its own adds its Dependabot updates
    (workflows / "jetstream-old.yaml").write_text("old\n")
    assert sync.check(synced) == [".github/workflows/jetstream-old.yaml isn't written by this jetstream release"]

    assert sync.sync(synced) == [".github/workflows/jetstream-old.yaml (deleted)"]
    assert not (workflows / "jetstream-old.yaml").exists()
    assert (workflows / "deploy.yaml").exists()


def test_sync_deletes_jetstream_skills_the_release_does_not_write(synced: Path) -> None:
    """A jetstream-* skill the release doesn't write is deleted, folders and all; the repo's own skills are kept."""
    skills: Path = synced / ".claude" / "skills"  # sync wrote jetstream-ship there
    (skills / "jetstream-old" / "references").mkdir(parents=True)
    (skills / "jetstream-old" / "SKILL.md").write_text("old\n")
    (skills / "jetstream-old" / "references" / "notes.md").write_text("old\n")
    (skills / "deploy").mkdir()
    (skills / "deploy" / "SKILL.md").write_text("the repo's own\n")
    assert sync.check(synced) == [
        ".claude/skills/jetstream-old/SKILL.md isn't written by this jetstream release",
        ".claude/skills/jetstream-old/references/notes.md isn't written by this jetstream release",
    ]

    assert sync.sync(synced) == [
        ".claude/skills/jetstream-old/SKILL.md (deleted)",
        ".claude/skills/jetstream-old/references/notes.md (deleted)",
    ]
    assert not (skills / "jetstream-old").exists()
    assert (skills / "deploy" / "SKILL.md").exists()
    assert (skills / "jetstream-ship" / "SKILL.md").exists()
    assert sync.check(synced) == []


def test_sync_replaces_the_docs_as_a_whole(synced: Path) -> None:
    """Syncing rewrites an edited doc, and deletes any doc or pack folder the release doesn't write."""
    docs: Path = synced / ".jetstream" / "docs"
    (docs / "core" / "markdown.md").write_text("edited\n")
    (docs / "core" / "old.md").write_text("# Old\n")
    (docs / "retired").mkdir()
    (docs / "retired" / "gone.md").write_text("# Gone\n")
    assert sync.check(synced) == [
        ".jetstream/docs/core/markdown.md differs from what jetstream writes",
        ".jetstream/docs/core/old.md isn't written by this jetstream release",
        ".jetstream/docs/retired/gone.md isn't written by this jetstream release",
    ]

    assert sync.sync(synced) == [
        ".jetstream/docs/core/markdown.md",
        ".jetstream/docs/core/old.md (deleted)",
        ".jetstream/docs/retired/gone.md (deleted)",
    ]
    assert not (docs / "core" / "old.md").exists()
    assert not (docs / "retired").exists()
    assert sync.check(synced) == []


# --- .gitignore


def test_sync_puts_the_block_first_and_keeps_the_repos_lines(repo: Path) -> None:
    """In a .gitignore with no block, sync puts the block first, then the repo's lines."""
    (repo / ".gitignore").write_text("/output/\n")
    sync.sync(repo)
    text: str = (repo / ".gitignore").read_text()
    assert text == sync.expected(("core",)).gitignore_block + "\n/output/\n"


def test_sync_replaces_only_the_block(synced: Path) -> None:
    """A changed block is replaced, and the repo's lines either side are kept."""
    gitignore: Path = synced / ".gitignore"
    block: str = gitignore.read_text()
    gitignore.write_text("/before/\n" + block.replace(".venv/\n", "") + "/after/\n")
    assert sync.check(synced) == [".gitignore's jetstream block differs from what jetstream writes"]

    sync.sync(synced)
    assert gitignore.read_text() == "/before/\n" + block + "/after/\n"


def test_check_needs_the_block(synced: Path) -> None:
    """A .gitignore without jetstream's block is a difference."""
    (synced / ".gitignore").write_text("/output/\n")
    assert sync.check(synced) == [".gitignore has no jetstream block"]


@pytest.mark.parametrize(
    "text",
    [
        "# >>> jetstream\n.venv/\n",  # no end
        "# <<< jetstream\n# >>> jetstream\n",  # wrong order
        "# >>> jetstream\n# <<< jetstream\n# >>> jetstream\n# <<< jetstream\n",  # two blocks
    ],
)
def test_bad_gitignore_markers_are_an_error(synced: Path, text: str) -> None:
    """Markers that aren't one start line followed by one end line are an error, not a guess."""
    (synced / ".gitignore").write_text(text)
    with pytest.raises(sync.SyncError, match="exactly one"):
        sync.sync(synced)


# --- the command


def test_check_command_names_each_difference(synced: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream check`` prints each difference and says to run sync, with its own exit status."""
    monkeypatch.chdir(synced)
    (synced / "mado.toml").write_text("changed\n")
    assert cli.main(["check"]) == cli.EXIT_DIFFERENT
    err: str = capsys.readouterr().err
    assert "*** jetstream: mado.toml differs from what jetstream writes\n" in err
    assert "run `jetstream sync`" in err


def test_sync_command_says_what_it_wrote(synced: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """``jetstream sync`` prints each file it wrote, and check then passes."""
    monkeypatch.chdir(synced / ".")
    (synced / "mado.toml").unlink()
    assert cli.main(["sync"]) == cli.EXIT_OK
    assert capsys.readouterr().out == "jetstream sync: wrote mado.toml\n"
    assert cli.main(["check"]) == cli.EXIT_OK


def test_commands_report_setup_errors_in_one_line(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """Outside a git repo, a command fails with one ``*** jetstream:`` line, not a traceback."""
    monkeypatch.chdir(tmp_path)
    assert cli.main(["check"]) == cli.EXIT_ERROR
    assert capsys.readouterr().err == "*** jetstream: not in a git repo\n"


def test_jetstream_passes_its_own_check() -> None:
    """The jetstream repo itself is what its own sync writes."""
    assert sync.check(ROOT) == [], "run jetstream sync"
