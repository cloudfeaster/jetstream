"""The ``jetstream`` command: ``sync``, ``check``, ``new-repo``, ``build-redirect``, ``apt-packages`` and ``python-versions``."""

from __future__ import annotations

import argparse
import datetime as dt
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Final

from jetstream import apt, coverage_floor, distributed, forbid_file_types, new_repo, redirect, sync

EXIT_OK: Final[int] = 0
EXIT_DIFFERENT: Final[int] = 1  # check found differences
EXIT_ERROR: Final[int] = 2  # the repo's setup is wrong, e.g. no [tool.jetstream] packs

COMMANDS: Final[dict[str, str]] = {
    "sync": "write jetstream's owned files, pyproject.toml keys and .gitignore block",
    "check": "fail if anything differs from what sync would write",
    "new-repo": "create a new repo's first pyproject.toml, then sync",
    "build-redirect": "write a redirect site's pages (redirect pack) into a folder",
    "apt-packages": "print the apt packages [tool.jetstream] apt-packages lists, one per line",
    "python-versions": "print the Python versions the repo's requires-python allows, one per line",
}


def build_parser() -> argparse.ArgumentParser:
    """Build the argument parser for the ``jetstream`` command."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(prog="jetstream", description="Shared development infrastructure for Cloudfeaster repos.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version('cloudfeaster-jetstream')}")
    subparsers: argparse._SubParsersAction[argparse.ArgumentParser] = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")
    for name, help_text in COMMANDS.items():
        subparser: argparse.ArgumentParser = subparsers.add_parser(name, help=help_text, description=help_text)
        if name == "new-repo":
            subparser.add_argument("--description", required=True, help="what the repo is, for pyproject.toml and README.md")
            subparser.add_argument("--name", help="the project's name (default: the repo folder's name)")
            subparser.add_argument("--pack", action="append", default=[], choices=[pack for pack in sync.PACKS if pack != "core"], help="a pack besides core; repeat for more")
            subparser.add_argument("--target", help="with --pack redirect: where the site sends visitors, such as https://example.com")
        if name == "build-redirect":
            subparser.add_argument("out", type=Path, help="the folder to write index.html and 404.html into")
    return parser


def run_sync(root: Path) -> int:
    """Write jetstream's files and keys into the repo, saying what changed."""
    changed: list[str] = sync.sync(root)
    for path in changed:
        sys.stdout.write(f"jetstream sync: wrote {path}\n")
    return EXIT_OK


def run_check(root: Path) -> int:
    """Fail, naming each difference, if the repo differs from what sync would write."""
    apt.read(root)  # raises SyncError if a name isn't a Debian package name
    distributed.read(root)  # raises SyncError if [tool.jetstream] distributed is wrong
    coverage_floor.read(root, dt.datetime.now(tz=dt.UTC).date())  # raises SyncError if [tool.jetstream.coverage] is wrong
    forbid_file_types.read(root)  # raises SyncError if [tool.jetstream.forbid-file-types] is wrong
    found: list[str] = sync.check(root)
    if not found:
        return EXIT_OK
    for line in found:
        sys.stderr.write(f"*** jetstream: {line}\n")
    sys.stderr.write("*** jetstream: run `jetstream sync` and commit what it changes\n")
    return EXIT_DIFFERENT


# What new-repo leaves to do, after it writes the files.
NEXT_STEPS: Final[str] = """
Next, in this repo:
  1. source cfg4dev.sh            # uv sync (writes uv.lock; a website gets package-lock.json too), installs the tools and the pre-commit hooks
  2. pre-commit run --all-files
  3. commit on a branch and open a pull request (.jetstream/docs/core/dev-workflow.md)

Before that pull request merges, an org owner, unless it's done (.jetstream/docs/core/new-repo.md):
  - sets the repo's jetstream custom property to true
  - sets up its Dependabot alert sync (.jetstream/docs/core/dependabot-alerts.md, "Adding a repo")
  - sets up its jetstream updates (.jetstream/docs/core/jetstream-update.md, "Adding a repo")
"""

# And for a redirect site, once that pull request merges.
REDIRECT_STEPS: Final[str] = """
Then, to put the redirect site live: .jetstream/docs/redirect/redirect.md, "Putting it live"
"""


def run_new_repo(root: Path, args: argparse.Namespace) -> int:
    """Write a new repo's first files, then sync, and say what's left to do."""
    for path in new_repo.new_repo(root, args.description, ("core", *args.pack), args.name, args.target):
        sys.stdout.write(f"jetstream new-repo: wrote {path}\n")
    sys.stdout.write(NEXT_STEPS)
    if "redirect" in args.pack:
        sys.stdout.write(REDIRECT_STEPS)
    return EXIT_OK


def run_build_redirect(root: Path, out: Path) -> int:
    """Write the redirect site's pages into ``out``, naming each one."""
    for path in redirect.build(root, out):
        sys.stdout.write(f"jetstream build-redirect: wrote {path}\n")
    return EXIT_OK


def run_apt_packages(root: Path) -> int:
    """Print the apt packages the repo lists, one per line, for jetstream-lint.yaml and cfg4dev.sh to install or check."""
    for name in apt.read(root):
        sys.stdout.write(f"{name}\n")
    return EXIT_OK


def run_python_versions(root: Path) -> int:
    """Print the Python versions the repo's requires-python allows, one per line, for jetstream-lint.yaml to run its checks on."""
    for python in sync.python_versions(root):
        sys.stdout.write(f"{python}\n")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    """Run the ``jetstream`` command and return its exit status."""
    args: argparse.Namespace = build_parser().parse_args(argv)
    try:
        root: Path = sync.repo_root()
        if args.command == "new-repo":
            return run_new_repo(root, args)
        if args.command == "build-redirect":
            return run_build_redirect(root, args.out)
        if args.command == "apt-packages":
            return run_apt_packages(root)
        if args.command == "python-versions":
            return run_python_versions(root)
        return run_sync(root) if args.command == "sync" else run_check(root)
    except (sync.SyncError, new_repo.NewRepoError) as e:
        sys.stderr.write(f"*** jetstream: {e}\n")
        return EXIT_ERROR


if __name__ == "__main__":
    sys.exit(main())
