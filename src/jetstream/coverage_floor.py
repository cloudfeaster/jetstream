"""A repo's dated exception to the coverage floor, ``[tool.jetstream.coverage]``.

The python pack fails the ``unit-tests`` hook below 80% coverage, jetstream's
``[tool.coverage.report] fail_under``. A repo that can't reach that yet, such
as one that has just adopted jetstream, lowers it for a while::

    [tool.jetstream.coverage]
    fail-under = 50
    expires = 2027-03-31
    reason = "adopted jetstream at 51%; tests being added"

The exception works as jetstream's others do (the ``exp:`` dates in
``.trivyignore`` and ``.pip-audit-ignore``): once ``expires`` has passed, the
hook fails until the repo reaches 80%, or renews the exception in a pull
request that says why. It can only lower the floor, to no less than 0, and
``expires`` can be at most MAX_DAYS away, so it's reviewed at least that often.

``run-unit-tests.sh`` runs this module to learn the floor (exit 0, printing
it, or nothing when there's no exception), and ``jetstream check`` checks the
table's form.

Usage::

    python -m jetstream.coverage_floor
"""

from __future__ import annotations

import datetime as dt
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

from jetstream.sync import SyncError, subtable

if TYPE_CHECKING:
    from jetstream.sync import TOMLTable, TOMLValue

TABLE: Final[str] = "[tool.jetstream.coverage]"
FLOOR: Final[float] = 80.0  # jetstream's [tool.coverage.report] fail_under (python pack)
MAX_DAYS: Final[int] = 183  # about 6 months
KEYS: Final[frozenset[str]] = frozenset({"fail-under", "expires", "reason"})


@dataclass(frozen=True)
class LoweredFloor:
    """A lowered coverage floor, until ``expires``, and why."""

    fail_under: float
    expires: dt.date
    reason: str


def from_config(config: TOMLTable, today: dt.date) -> LoweredFloor | None:
    """Return a parsed pyproject.toml's coverage exception, or None if it has none; raise SyncError if the table is wrong."""
    table: TOMLTable = subtable(config, "tool", "jetstream", "coverage")
    if not table:
        return None
    unknown: list[str] = sorted(set(table) - KEYS)
    if unknown:
        msg: str = f"unknown key(s) in {TABLE}: {', '.join(unknown)}; the keys are fail-under, expires and reason"
        raise SyncError(msg)
    fail_under: TOMLValue | None = table.get("fail-under")
    if isinstance(fail_under, bool) or not isinstance(fail_under, int | float) or not 0 <= fail_under <= FLOOR:
        msg: str = f"{TABLE} fail-under must be a number from 0 to {FLOOR:g}: the exception can only lower the floor"
        raise SyncError(msg)
    expires: TOMLValue | None = table.get("expires")
    if isinstance(expires, dt.datetime) or not isinstance(expires, dt.date):
        msg: str = f"{TABLE} expires must be a date, such as {today + dt.timedelta(days=90)}"
        raise SyncError(msg)
    if (expires - today).days > MAX_DAYS:
        msg: str = f"{TABLE} expires is {expires}, more than {MAX_DAYS} days away: renew the exception later, rather than for longer"
        raise SyncError(msg)
    reason: TOMLValue | None = table.get("reason")
    if not isinstance(reason, str) or not reason.strip():
        msg: str = f"{TABLE} reason must say why coverage is below {FLOOR:g}%"
        raise SyncError(msg)
    return LoweredFloor(float(fail_under), expires, reason)


def read(root: Path, today: dt.date) -> LoweredFloor | None:
    """Return ``root``'s coverage exception, as ``from_config`` does; a repo with no pyproject.toml has none."""
    try:
        config: TOMLTable = tomllib.loads((root / "pyproject.toml").read_text())
    except FileNotFoundError:
        return None
    except tomllib.TOMLDecodeError as e:
        msg: str = f"can't parse pyproject.toml: {e}"
        raise SyncError(msg) from e
    return from_config(config, today)


def main(root: Path, today: dt.date) -> int:
    """Print the floor to use instead of jetstream's, if any (exit 0); exit 1 if the exception has expired, and 2 if it's wrong."""
    try:
        floor: LoweredFloor | None = read(root, today)
    except SyncError as e:
        sys.stderr.write(f"*** {e}\n")
        return 2
    if floor is None:
        return 0
    if today > floor.expires:
        sys.stderr.write(
            f"*** {TABLE} expired on {floor.expires}: raise coverage to {FLOOR:g}%, or renew the exception in a pull request that says why (.jetstream/docs/python/python.md)\n",
        )
        return 1
    sys.stderr.write(f"note: {TABLE} lowers the coverage floor to {floor.fail_under:g}% until {floor.expires}: {floor.reason}\n")
    sys.stdout.write(f"{floor.fail_under:g}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(Path.cwd(), dt.datetime.now(tz=dt.UTC).date()))
