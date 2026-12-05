"""``jetstream build-redirect``: a redirect site's pages, from ``[tool.jetstream.redirect] target`` (the redirect pack).

A redirect site is a GitHub Pages site whose custom domain is another domain
the owner has, such as ``example.ca``, and which sends every visitor on to the
target, such as ``https://example.com``. Pages can't send a status code or a
header, so the page sends the browser on: ``location.replace`` with the same
path, query and fragment, keeping the redirect page out of the history. Pages
serves ``404.html`` for every path that doesn't exist, so it's the same page as
``index.html``. A browser without JavaScript gets a meta refresh to the
target's home page, and search engines a canonical link.

The target is checked against TARGET, which allows only lowercase letters,
digits, ``-`` and ``.`` after ``https://``, so it goes into the page as it is,
with nothing to escape.
"""

from __future__ import annotations

import json
import re
import string
import tomllib
from typing import TYPE_CHECKING, Any, Final, TypeIs

from jetstream import sync

if TYPE_CHECKING:
    from pathlib import Path

TARGET: Final[re.Pattern[str]] = re.compile(r"https://[a-z0-9-]+(\.[a-z0-9-]+)+")
TARGET_FORM: Final[str] = 'https:// and a lowercase domain, with nothing after it, such as "https://example.com"'
KEYS: Final[frozenset[str]] = frozenset({"target"})

# Pages serves index.html for / and 404.html for every path that doesn't exist.
PAGES: Final[tuple[str, ...]] = ("index.html", "404.html")

# The refresh is in noscript: outside it, it could cut the script's redirect short.
PAGE: Final[string.Template] = string.Template("""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>$domain</title>
<link rel="canonical" href="$target/">
<script>location.replace("$target" + location.pathname + location.search + location.hash);</script>
<noscript><meta http-equiv="refresh" content="0; url=$target/"></noscript>
</head>
<body>
<p>This site is at <a href="$target/">$domain</a>.</p>
</body>
</html>
""")


def is_target(target: object) -> TypeIs[str]:
    """Return whether ``target`` is https:// and a lowercase domain, with nothing after it."""
    return isinstance(target, str) and TARGET.fullmatch(target) is not None


def read_target(root: Path) -> str:
    """Return ``root``'s ``[tool.jetstream.redirect] target``, or raise SyncError, in one line, if it's missing or isn't TARGET_FORM."""
    config: dict[str, Any] = tomllib.loads((root / "pyproject.toml").read_text())
    table: dict[str, Any] = config.get("tool", {}).get("jetstream", {}).get("redirect", {})
    unknown: list[str] = sorted(set(table) - KEYS)
    if unknown:
        msg: str = f"unknown key in [tool.jetstream.redirect]: {', '.join(unknown)}"
        raise sync.SyncError(msg)
    if "target" not in table:
        msg: str = 'pyproject.toml needs [tool.jetstream.redirect] target, such as "https://example.com"'
        raise sync.SyncError(msg)
    target: object = table["target"]
    if not is_target(target):
        msg: str = f"[tool.jetstream.redirect] target is {json.dumps(target)}, which isn't {TARGET_FORM}"
        raise sync.SyncError(msg)
    return target


def page(target: str) -> str:
    """Return the page that sends a visitor on to the same path at ``target``."""
    return PAGE.substitute(target=target, domain=target.removeprefix("https://"))


def build(root: Path, out: Path) -> list[Path]:
    """Write the redirect site's pages, for the repo at ``root``, into ``out``; return them."""
    text: str = page(read_target(root))
    out.mkdir(parents=True, exist_ok=True)
    written: list[Path] = [out / name for name in PAGES]
    for path in written:
        path.write_text(text)
    return written
