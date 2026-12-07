"""``jetstream apt-packages``: the apt packages a repo lists in ``[tool.jetstream] apt-packages``.

A repo whose code or tests run a program that isn't a Python package, such as
ExifTool, lists its Debian/Ubuntu package there. ``jetstream-lint.yaml``
installs them before the hooks, and ``cfg4dev.sh`` says which aren't installed
on a Debian or Ubuntu machine.

Each name must be a Debian package name, so a name can't carry anything else
to the shell that installs it.
"""

from __future__ import annotations

import re
import tomllib
from typing import TYPE_CHECKING, Final

from jetstream.sync import SyncError, subtable

if TYPE_CHECKING:
    from pathlib import Path

    from jetstream.sync import TOMLTable, TOMLValue

KEY: Final[str] = "apt-packages"

# Debian Policy 5.6.1: lower case letters, digits, "+", "-" and ".", at least
# two characters, starting with a letter or digit.
PACKAGE_NAME: Final[re.Pattern[str]] = re.compile(r"[a-z0-9][a-z0-9.+-]+")


def read(root: Path) -> tuple[str, ...]:
    """Return ``root``'s ``[tool.jetstream] apt-packages``, or raise SyncError if one isn't a Debian package name."""
    try:
        config: TOMLTable = tomllib.loads((root / "pyproject.toml").read_text())
    except FileNotFoundError as e:
        msg: str = f"no pyproject.toml in {root}"
        raise SyncError(msg) from e
    except tomllib.TOMLDecodeError as e:
        msg: str = f"can't parse pyproject.toml: {e}"
        raise SyncError(msg) from e

    value: TOMLValue | None = subtable(config, "tool", "jetstream").get(KEY)
    if value is None:
        return ()
    names: list[str] = [name for name in value if isinstance(name, str)] if isinstance(value, list) else []
    if not isinstance(value, list) or len(names) != len(value):
        msg: str = f'[tool.jetstream] {KEY} must be a list of package names, such as ["libimage-exiftool-perl"]'
        raise SyncError(msg)
    invalid: list[str] = [name for name in names if not PACKAGE_NAME.fullmatch(name)]
    if invalid:
        msg: str = f"[tool.jetstream] {KEY} has names that aren't Debian package names: {', '.join(repr(name) for name in invalid)}"
        raise SyncError(msg)
    return tuple(dict.fromkeys(names))
