"""``[tool.jetstream] distributed``: whether a repo is ever distributed.

licensing.md decides license questions by whether third-party software ends
up in something Cloudfeaster distributes. A repo that never is, such as a
research tool that only runs on its owner's machine, sets
``distributed = false``: its product dependencies then count as development
tools, and the python pack's product license check passes. The default is
``true``, so a repo is checked unless it says otherwise.

A site is published, so a repo with the website or redirect pack can't set it.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from jetstream.sync import SyncError, read_pyproject, subtable

if TYPE_CHECKING:
    from pathlib import Path

    from jetstream.sync import TOMLTable, TOMLValue

KEY: Final[str] = "distributed"

# Packs whose repo is published, as a site, so it can't be undistributed.
PUBLISHED_PACKS: Final[tuple[str, ...]] = ("website", "redirect")


def from_config(config: TOMLTable) -> bool:
    """Return a parsed pyproject.toml's ``[tool.jetstream] distributed`` (``True`` if unset), or raise SyncError if it isn't a boolean, or is false for a published pack."""
    table: TOMLTable = subtable(config, "tool", "jetstream")
    value: TOMLValue = table.get(KEY, True)
    if not isinstance(value, bool):
        msg: str = f"[tool.jetstream] {KEY} must be true or false"
        raise SyncError(msg)
    packs: TOMLValue | None = table.get("packs")
    published: list[str] = [pack for pack in PUBLISHED_PACKS if isinstance(packs, list) and pack in packs]
    if not value and published:
        msg: str = f"[tool.jetstream] {KEY} = false can't be used with the {published[0]} pack, which publishes the repo as a site"
        raise SyncError(msg)
    return value


def read(root: Path) -> bool:
    """Return ``root``'s ``[tool.jetstream] distributed``, as ``from_config`` does."""
    return from_config(read_pyproject(root))
