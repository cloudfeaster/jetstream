"""The ``forbid-file-types`` hook: no data files, such as ``*.pdf`` and ``*.csv``, in the repo or its history.

A data file can hold real customer or account data, or belong to a published
dataset, which licensing.md says is never committed. jetstream's list,
FORBIDDEN, is the same in every repo. A repo can forbid more types, and allow
files such as test fixtures by path, but can't take a type off the list:

.. code-block:: toml

    [tool.jetstream.forbid-file-types]
    extend = ["*.feather"]
    allow = ["tests/fixtures/*.csv"]

    [[tool.jetstream.forbid-file-types.history]]
    commit = "0123456789abcdef0123456789abcdef01234567"
    path = "data/sample.csv"
    reason = "made-up data; reviewed 2026-12-27"

``extend``'s globs match a file's name, in any folder, whatever its case.
``allow``'s match its whole path from the repo's root, where ``*`` stays
within a folder and ``**`` is any number of them. Both apply to the history
too. A ``history`` exception lets through one path as one commit left it, so
unlike ``allow`` it can't let in a new file, or a new version of the old one.

``run-forbid-file-types.sh`` runs git, and then this module on what it lists
(exit 1 if a file is forbidden, 2 if the table is wrong). ``jetstream check``
checks the table's form.

Usage::

    python -m jetstream.forbid_file_types <tracked> <history>

``<tracked>`` is a file holding ``git ls-files -z``'s output, and
``<history>`` one holding ``git diff-tree --stdin -z``'s: for each commit, its
SHA, and then, for each file it added or changed, a line starting with ``:``
and the path, all NUL-separated.
"""

from __future__ import annotations

import fnmatch
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import TYPE_CHECKING, Final

from jetstream.sync import SyncError, subtable

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from jetstream.sync import TOMLTable, TOMLValue

KEY: Final[str] = "forbid-file-types"
TABLE: Final[str] = f"[tool.jetstream.{KEY}]"
KEYS: Final[frozenset[str]] = frozenset({"extend", "allow", "history"})
HISTORY: Final[str] = f"[[tool.jetstream.{KEY}.history]]"
HISTORY_KEYS: Final[frozenset[str]] = frozenset({"commit", "path", "reason"})
FULL_SHA: Final[re.Pattern[str]] = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")  # SHA-1 or SHA-256
DOCS: Final[str] = ".jetstream/docs/core/dev-environment.md"

FORBIDDEN: Final[tuple[str, ...]] = ("*.pdf", "*.db", "*.sqlite", "*.sqlite3", "*.xlsx", "*.xls", "*.ods", "*.csv", "*.parquet")


@dataclass(frozen=True)
class Settings:
    """A repo's own forbidden types, the paths it allows, and the (commit, path) pairs it excepts in its history."""

    extend: tuple[str, ...] = ()
    allow: tuple[str, ...] = ()
    history: frozenset[tuple[str, str]] = frozenset()


def globs(table: TOMLTable, key: str) -> tuple[str, ...]:
    """Return the list of globs at ``key``, empty if unset, or raise SyncError if it isn't a list of strings."""
    value: TOMLValue = table.get(key, [])
    strings: list[str] = [glob for glob in value if isinstance(glob, str)] if isinstance(value, list) else []
    if not isinstance(value, list) or len(strings) != len(value):
        msg: str = f"{TABLE} {key} must be a list of globs, each a string"
        raise SyncError(msg)
    return tuple(strings)


def history_exceptions(table: TOMLTable) -> frozenset[tuple[str, str]]:
    """Return the (commit, path) pairs in ``history``, or raise SyncError if one isn't a full SHA, a path and a reason."""
    value: TOMLValue = table.get("history", [])
    entries: list[TOMLTable] = [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []
    if not isinstance(value, list) or len(entries) != len(value):
        msg: str = f"{TABLE} history must be a list of tables, each {HISTORY}"
        raise SyncError(msg)
    pairs: set[tuple[str, str]] = set()
    for entry in entries:
        commit: TOMLValue | None = entry.get("commit")
        path: TOMLValue | None = entry.get("path")
        reason: TOMLValue | None = entry.get("reason")
        if set(entry) != HISTORY_KEYS or not isinstance(path, str) or not path:
            msg: str = f"each {HISTORY} must have a commit, a path and a reason, and nothing else"
            raise SyncError(msg)
        if not isinstance(commit, str) or not FULL_SHA.fullmatch(commit):
            msg: str = f"{HISTORY} commit must be a full commit SHA: {commit!r}"
            raise SyncError(msg)
        if not isinstance(reason, str) or not reason.strip():
            msg: str = f"{HISTORY} reason must say why {path} can stay in the history"
            raise SyncError(msg)
        pairs.add((commit, path))
    return frozenset(pairs)


def from_config(config: TOMLTable) -> Settings:
    """Return a parsed pyproject.toml's settings, or raise SyncError if the table is wrong."""
    table: TOMLValue = subtable(config, "tool", "jetstream").get(KEY, {})
    if not isinstance(table, dict):
        msg: str = f"[tool.jetstream] {KEY} must be a table, {TABLE}"
        raise SyncError(msg)
    unknown: list[str] = sorted(set(table) - KEYS)
    if unknown:
        msg: str = f"unknown key(s) in {TABLE}: {', '.join(unknown)}; the keys are extend, allow and history"
        raise SyncError(msg)
    settings: Settings = Settings(globs(table, "extend"), globs(table, "allow"), history_exceptions(table))
    # These would never match a file's name, so the type would silently not be forbidden.
    invalid: list[str] = [glob for glob in settings.extend if not glob or "/" in glob]
    if invalid:
        msg: str = f"{TABLE} extend has globs that can't match a file's name, such as \"*.feather\": {', '.join(repr(glob) for glob in invalid)}"
        raise SyncError(msg)
    return settings


def read(root: Path) -> Settings:
    """Return ``root``'s settings, as ``from_config`` does; a repo with no pyproject.toml has none."""
    try:
        config: TOMLTable = tomllib.loads((root / "pyproject.toml").read_text())
    except FileNotFoundError:
        return Settings()
    except tomllib.TOMLDecodeError as e:
        msg: str = f"can't parse pyproject.toml: {e}"
        raise SyncError(msg) from e
    return from_config(config)


def forbidden(paths: Iterable[str], settings: Settings) -> list[str]:
    """Return the ``paths``, relative to the repo's root, that are of a forbidden type and aren't allowed."""
    types: list[str] = [glob.lower() for glob in (*FORBIDDEN, *settings.extend)]
    found: list[str] = []
    for path in paths:
        pure: PurePosixPath = PurePosixPath(path)
        if any(fnmatch.fnmatchcase(pure.name.lower(), glob) for glob in types) and not any(pure.full_match(glob) for glob in settings.allow):
            found.append(path)
    return found


def split(listing: bytes) -> list[str]:
    """Return the NUL-separated items in ``listing``, git's output."""
    return [item.decode(errors="backslashreplace") for item in listing.split(b"\0") if item]


def forbidden_in_history(listing: bytes, settings: Settings) -> list[tuple[str, str]]:
    """Return the (commit, path) of each forbidden file a commit in ``listing`` added or changed, without the repo's exceptions."""
    found: list[tuple[str, str]] = []
    commit: str = ""
    items: Iterator[str] = iter(split(listing))
    for item in items:
        if not item.startswith(":"):
            commit = item
            continue
        path: str = next(items)
        if (commit, path) not in settings.history and forbidden([path], settings):
            found.append((commit, path))
    return found


def main(root: Path, tracked: bytes, history: bytes) -> int:
    """Name each forbidden file that's tracked or in the history; exit 1 if there are any, and 2 if the settings are wrong."""
    try:
        settings: Settings = read(root)
    except SyncError as e:
        sys.stderr.write(f"*** {e}\n")
        return 2
    now: list[str] = forbidden(split(tracked), settings)
    for path in now:
        sys.stderr.write(f"Forbidden file type: {path}\n")
    if now:
        sys.stderr.write(
            f"*** data files aren't committed: take each one above out of git (git rm --cached; commits that have it keep it) and gitignore it, or, if it's safe to publish, such as made-up test data, add its path to {TABLE} allow ({DOCS})\n",
        )
    before: list[tuple[str, str]] = forbidden_in_history(history, settings)
    for commit, path in before:
        sys.stderr.write(f"Forbidden file type in the history: commit {commit}: {path}\n")
    if before:
        sys.stderr.write(
            f"*** the commits above still hold data files, even any deleted since: rewrite your branch if they're only on it, and see {DOCS} (Data files in the history) if they're on main: rewriting-history.md, beside it, says how to rewrite main\n",
        )
    return 1 if now or before else 0


if __name__ == "__main__":
    sys.exit(main(Path.cwd(), Path(sys.argv[1]).read_bytes(), Path(sys.argv[2]).read_bytes()))
