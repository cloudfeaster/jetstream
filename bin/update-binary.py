#!/usr/bin/env python3
"""Bump a binary tool's pin in binaries.toml, or check every pin is current.

    bin/update-binary.py TOOL VERSION   pin TOOL to VERSION
    bin/update-binary.py TOOL           pin TOOL to its latest release
    bin/update-binary.py --all          pin every tool that's behind to its latest release
    bin/update-binary.py --check        fail if any pin is behind its latest release, or GitHub reports a different license
    bin/update-binary.py --check -v     ... and report every tool's pinned and latest versions

A release is only used once it's at least 7 days old (the cooldown, as for
uv's exclude-newer and Dependabot), unless VERSION names it explicitly.
Each SHA-256 is of the release asset itself, downloaded from github.com, and
must match the checksums file the project publishes in the same release (the
pin's `checksums`).

A bump fails if the tool's license file (the pin's `license-file`, or LICENSE)
isn't the same in the pinned release and the new one, so that someone reads
it. Once they have, add --license-reviewed.

A bump doesn't use the GitHub API, so it works from any IP. An org with an IP
allow list (aquasecurity, for trivy) refuses any API token from an IP that
isn't on its list, such as a GitHub runner's, even for a public repo
(https://github.com/aquasecurity/trivy/issues/10567).

--check does use the API: set GITHUB_TOKEN to avoid its 60 requests/hour
limit. For a tool whose org's allow list refuses the token, it reads the
latest release from github.com's pages instead, and leaves its license to be
checked when it's bumped, since a pinned version's license can't change.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http import HTTPStatus
from pathlib import Path
from typing import TYPE_CHECKING, Final, NotRequired, TypedDict, cast

import tomlkit

if TYPE_CHECKING:
    from collections.abc import Generator

    from tomlkit.items import AbstractTable

PINS_PATH: Final[Path] = Path(__file__).resolve().parent.parent / "binaries.toml"
COOLDOWN: Final[dt.timedelta] = dt.timedelta(days=7)
API_TIMEOUT_SECONDS: Final[int] = 30


class Release(TypedDict):
    """A GitHub release, as the API reports it."""

    tag_name: str
    published_at: str


class License(TypedDict):
    """A repo's license, as the GitHub API reports it."""

    spdx_id: str | None


class Repo(TypedDict):
    """The part of a repo the GitHub API reports that's used here."""

    license: NotRequired[License | None]


class PlatformPin(TypedDict):
    """A tool's pin for one platform, in binaries.toml."""

    platform: str
    sha256: str


# A tool's pin in binaries.toml (its keys have hyphens, so it's declared this way).
Pin = TypedDict(
    "Pin",
    {
        "repo": str,
        "license": str,
        "github-license": NotRequired[str],
        "license-file": NotRequired[str],
        "version": str,
        "tag": str,
        "asset": str,
        "member": NotRequired[str],
        "checksums": str,
        "platforms": dict[str, PlatformPin],
    },
)


class UpdateError(Exception):
    """A problem to report in one line."""


class AllowListError(UpdateError):
    """The GitHub API refused GITHUB_TOKEN, because the repo's org has an IP allow list that this IP isn't on."""


def github_api(path: str) -> object:
    """GET ``path`` from the GitHub REST API, with GITHUB_TOKEN if it's set; return the JSON value."""
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    token: str | None = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    try:
        # The URL is written out here, so ruff's S310 can see it's https; bandit's B310 can't.
        with urllib.request.urlopen(urllib.request.Request(f"https://api.github.com/{path}", headers=headers), timeout=API_TIMEOUT_SECONDS) as response:  # nosec B310
            return json.load(response)
    except urllib.error.HTTPError as e:
        error: str = f"GitHub API {path}: {e.code} {e.reason}{why(e)}"
        if token and e.code == HTTPStatus.FORBIDDEN and "IP allow list" in error:
            raise AllowListError(error) from e
        raise UpdateError(error) from e
    except OSError as e:  # a URLError, or a timeout while waiting for the response
        msg: str = f"GitHub API {path}: {getattr(e, 'reason', e)}"
        raise UpdateError(msg) from e


def why(error: urllib.error.HTTPError) -> str:
    """Return GitHub's reason for refusing a request, and its rate-limit headers, to add to the error."""
    reason: str = ""
    try:
        message: object = json.loads(error.read()).get("message")
    except (ValueError, AttributeError):
        message = None
    if isinstance(message, str) and message:
        reason = f": {message}"
    limits: list[str] = []
    if (remaining := error.headers.get("x-ratelimit-remaining")) is not None:
        limits.append(f"{remaining} requests left")
    if (reset := error.headers.get("x-ratelimit-reset")) is not None and remaining == "0":
        limits.append(f"resets {dt.datetime.fromtimestamp(int(reset), dt.UTC):%Y-%m-%d %H:%M} UTC")
    if (retry_after := error.headers.get("retry-after")) is not None:
        limits.append(f"retry after {retry_after}s")
    if limits:
        reason += f" (rate limit: {', '.join(limits)})"
    return reason


def version_from_tag(tag_template: str, tag: str) -> str:
    """Return the version in ``tag``, given a template such as ``v{version}``."""
    prefix: str
    suffix: str
    prefix, _, suffix = tag_template.partition("{version}")
    if not (tag.startswith(prefix) and tag.endswith(suffix)):
        msg: str = f"release tag {tag} doesn't match {tag_template}"
        raise UpdateError(msg)
    return tag[len(prefix) : len(tag) - len(suffix)]


def released_at(release: Release) -> dt.datetime:
    """Return when ``release`` was published."""
    return dt.datetime.fromisoformat(release["published_at"])


def is_past_cooldown(release: Release, now: dt.datetime) -> bool:
    """Return whether ``release`` is old enough to pin."""
    return now - released_at(release) >= COOLDOWN


@contextlib.contextmanager
def reporting_errors(url: str) -> Generator[None]:
    """Turn a failure to GET ``url`` into an UpdateError that names it."""
    try:
        yield
    except urllib.error.HTTPError as e:
        msg: str = f"{url}: {e.code} {e.reason}"
        raise UpdateError(msg) from e
    except OSError as e:  # a URLError, or a timeout while reading the body
        msg: str = f"{url}: {e}"
        raise UpdateError(msg) from e


# Each URL is written out in its urlopen call, so ruff's S310 can see it's https; bandit's B310 can't.


def fetch(path: str) -> tuple[str, str]:
    """GET a page or release asset, by its URL after https://github.com/, following redirects; return the URL it ended at, and its text."""
    with reporting_errors(f"https://github.com/{path}"), urllib.request.urlopen(f"https://github.com/{path}", timeout=API_TIMEOUT_SECONDS) as response:  # nosec B310
        return response.geturl(), response.read().decode()


def fetch_sha256(path: str) -> str:
    """GET a release asset, by its URL after https://github.com/, and return its SHA-256."""
    with reporting_errors(f"https://github.com/{path}"), urllib.request.urlopen(f"https://github.com/{path}", timeout=API_TIMEOUT_SECONDS) as response:  # nosec B310
        return hashlib.file_digest(response, "sha256").hexdigest()


def fetch_raw(path: str) -> bytes:
    """GET a file in a repo, by its URL after https://raw.githubusercontent.com/ (<owner>/<repo>/<tag>/<file>)."""
    with reporting_errors(f"https://raw.githubusercontent.com/{path}"), urllib.request.urlopen(f"https://raw.githubusercontent.com/{path}", timeout=API_TIMEOUT_SECONDS) as response:  # nosec B310
        return response.read()


def fetch_text(path: str) -> str:
    """GET a release asset, by its URL after https://github.com/, as text."""
    return fetch(path)[1]


def latest_release_from_web(repo: str) -> Release:
    """Return ``repo``'s latest release, its tag_name and published_at, from github.com's pages rather than its API.

    The tag is where /releases/latest redirects to. The date is the release's
    <updated> in /releases.atom, which lists the 10 newest releases: it's when
    the release was last changed, at or after it was published, so the
    cooldown is never shorter than the API's would be.
    """
    url: str = fetch(f"{repo}/releases/latest")[0]
    # under the repo's new name, if it's been renamed or moved
    page: re.Match[str] | None = re.fullmatch(r"https://github\.com/[^/]+/[^/]+/releases/tag/([^/?#]+)", url)
    if not page:
        msg: str = f"https://github.com/{repo}/releases/latest went to {url}, not a release"
        raise UpdateError(msg)
    tag: str = urllib.parse.unquote(page[1])
    for entry in re.findall(r"<entry>(.*?)</entry>", fetch_text(f"{repo}/releases.atom"), re.DOTALL):
        found: re.Match[str] | None = re.search(r"<id>tag:github\.com,2008:Repository/\d+/(.+?)</id>.*?<updated>(.+?)</updated>", entry, re.DOTALL)
        if found and found[1] == tag:
            return {"tag_name": tag, "published_at": found[2]}
    msg = f"https://github.com/{repo}/releases.atom has no release {tag}"
    raise UpdateError(msg)


def parse_checksums(text: str) -> dict[str, str]:
    """Parse ``sha256sum`` output (``<hex>  [*]<file>`` per line) into {file name: SHA-256}."""
    result: dict[str, str] = {}
    for line in text.splitlines():
        match line.split(maxsplit=1):
            case [digest, path]:
                name: str = path.strip().lstrip("*").rsplit("/", 1)[-1]
                result[name] = digest.lower()
    return result


def platform_digests(pin: Pin, version: str) -> dict[str, str]:
    """Return the SHA-256 of each platform's asset for ``version``, checked against the project's checksums."""
    release: str = pin["tag"].format(version=version)
    downloads: str = f"{pin['repo']}/releases/download/{release}"
    published: dict[str, dict[str, str]] = {}  # checksums file name -> its parsed contents
    result: dict[str, str] = {}
    for tag, platform_pin in pin["platforms"].items():
        asset: str = pin["asset"].format(version=version, platform=platform_pin["platform"])
        checksums: str = pin["checksums"].format(version=version, asset=asset)
        if checksums not in published:
            published[checksums] = parse_checksums(fetch_text(f"{downloads}/{checksums}"))
        if asset not in published[checksums]:
            msg: str = f"{checksums} in release {release} has no entry for {asset}"
            raise UpdateError(msg)
        sha256: str = fetch_sha256(f"{downloads}/{asset}")
        if published[checksums][asset] != sha256:
            msg: str = f"{asset}: its SHA-256 {sha256} doesn't match {published[checksums][asset]} in {checksums}"
            raise UpdateError(msg)
        result[tag] = sha256
    return result


def check_license_file(tool: str, pin: Pin, version: str) -> None:
    """Raise UpdateError if ``tool``'s license file isn't the same in ``version`` as in the pinned version."""
    file: str = pin.get("license-file", "LICENSE")
    old: str = pin["tag"].format(version=pin["version"])
    new: str = pin["tag"].format(version=version)
    if fetch_raw(f"{pin['repo']}/{old}/{file}") != fetch_raw(f"{pin['repo']}/{new}/{file}"):
        msg: str = (
            f"{tool}: its license file, {file}, differs between {old} and {new}; read https://github.com/{pin['repo']}/blob/{new}/{file}, "
            f"update its license in {PINS_PATH.name} if that changed, then run bin/update-binary.py {tool} {version} --license-reviewed"
        )
        raise UpdateError(msg)


def update(pins: tomlkit.TOMLDocument, tool: str, version: str | None, now: dt.datetime, *, license_reviewed: bool = False) -> str:
    """Pin ``tool`` to ``version`` (or its latest release) in ``pins``; return a summary line."""
    if tool not in pins:
        msg: str = f"no tool {tool} in {PINS_PATH.name}; tools are {', '.join(pins)}"
        raise UpdateError(msg)
    table: AbstractTable = cast("AbstractTable", pins[tool])  # edited in place, to keep binaries.toml's layout
    pin: Pin = cast("Pin", table.unwrap())
    if version is None:
        release: Release = latest_release_from_web(pin["repo"])
        version = version_from_tag(pin["tag"], release["tag_name"])
        if not is_past_cooldown(release, now):
            msg: str = f"{tool} {version} was released {released_at(release):%Y-%m-%d}, under {COOLDOWN.days} days ago; wait, or name the version to pin it anyway"
            raise UpdateError(
                msg,
            )

    if not license_reviewed:
        check_license_file(tool, pin, version)
    digests: dict[str, str] = platform_digests(pin, version)
    old_version: str = pin["version"]
    table["version"] = version
    platforms: AbstractTable = cast("AbstractTable", table["platforms"])
    for tag, sha256 in digests.items():
        cast("AbstractTable", platforms[tag])["sha256"] = sha256
    if old_version == version:
        return f"{tool} {version}: already pinned; its assets' SHA-256s match the project's checksums"
    return f"{tool}: {old_version} -> {version}"


def update_all(pins: tomlkit.TOMLDocument, now: dt.datetime) -> tuple[list[str], list[str]]:
    """Pin every tool that's behind a release past the cooldown to it; return a summary line for each, and a line for each tool that failed."""
    updated: list[str] = []
    failed: list[str] = []
    for tool, pin in cast("dict[str, Pin]", pins.unwrap()).items():
        try:
            release: Release = latest_release_from_web(pin["repo"])
            latest: str = version_from_tag(pin["tag"], release["tag_name"])
            if latest != pin["version"] and is_past_cooldown(release, now):
                updated.append(update(pins, tool, latest, now))
        except UpdateError as e:
            # Bump the other tools anyway, so one failure doesn't hold them back.
            failed.append(f"{tool}: couldn't update: {str(e).removeprefix(f'{tool}: ')}")
    return updated, failed


def license_change(tool: str, pin: Pin) -> str | None:
    """Return a line if GitHub reports a different license for ``tool``'s repo than its pin records."""
    recorded: str = pin.get("github-license", pin["license"])
    repo: Repo = cast("Repo", github_api(f"repos/{pin['repo']}"))
    license_: License | None = repo.get("license")
    reported: str = (license_ and license_.get("spdx_id")) or "none"
    if reported == recorded:
        return None
    return f"{tool}: GitHub reports the license {reported}, not {recorded}; review it, and update its license in {PINS_PATH.name}"


def latest_and_license(tool: str, pin: Pin) -> tuple[Release, str | None, str]:
    """Return ``tool``'s latest release, a line if its license changed, and a note to add to its report.

    If the API refuses GITHUB_TOKEN because of the org's IP allow list, the
    release comes from github.com's pages, and the license isn't compared.
    """
    try:
        return cast("Release", github_api(f"repos/{pin['repo']}/releases/latest")), license_change(tool, pin), ""
    except AllowListError:
        note: str = "; license not compared, as the org's IP allow list refuses the API here, so bumping it compares it"
        return latest_release_from_web(pin["repo"]), None, note


def check(pins: tomlkit.TOMLDocument, now: dt.datetime, *, verbose: bool = False) -> list[str]:
    """Return a line for each tool whose latest release past the cooldown isn't the pinned one, whose license changed, or that couldn't be checked.

    With ``verbose``, also print each tool's pinned and latest versions, and what that means.
    """
    stale: list[str] = []
    for tool, pin in cast("dict[str, Pin]", pins.unwrap()).items():
        try:
            release: Release
            changed: str | None
            note: str
            release, changed, note = latest_and_license(tool, pin)
            latest: str = version_from_tag(pin["tag"], release["tag_name"])
        except UpdateError as e:
            # Check the other tools anyway, so one failure doesn't hide what they'd report.
            stale.append(f"{tool}: couldn't check: {e}")
            if verbose:
                sys.stdout.write(stale[-1] + "\n")
            continue
        status: str
        if latest == pin["version"]:
            status = "up to date"
        elif not is_past_cooldown(release, now):
            status = f"in the cooldown until {released_at(release) + COOLDOWN:%Y-%m-%d}, so {pin['version']} stays"
        else:
            status = "needs updating"
            stale.append(
                f"{tool} {pin['version']} is outdated: {latest} was released {released_at(release):%Y-%m-%d}; run bin/update-binary.py {tool}",
            )
        if changed:
            stale.append(changed)
        if verbose:
            sys.stdout.write(f"{tool}: pinned {pin['version']}; latest {latest} ({released_at(release):%Y-%m-%d}): {status}{note}\n")
    return stale


def main(argv: list[str] | None = None) -> int:
    """Run the command line."""
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="fail if any pin is behind its latest release, or GitHub reports a different license")
    parser.add_argument("--all", action="store_true", help="update every tool that's behind its latest release; if one fails, still update the others")
    parser.add_argument("--license-reviewed", action="store_true", help="with TOOL, update it even though its license file changed, because you've read it")
    parser.add_argument("-v", "--verbose", action="store_true", help="with --check, report every tool, not just outdated ones")
    parser.add_argument("tool", nargs="?", help="the tool to update")
    parser.add_argument("version", nargs="?", help="the version to pin (default: the latest release)")
    args: argparse.Namespace = parser.parse_args(argv)
    if [args.check, args.all, bool(args.tool)].count(True) != 1:
        parser.error("give one of --check, --all or a TOOL")
    if args.license_reviewed and not args.tool:
        parser.error("--license-reviewed needs a TOOL")

    now: dt.datetime = dt.datetime.now(dt.UTC)
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS_PATH.read_text())
    failed: list[str] = []
    try:
        if args.check:
            stale: list[str] = check(pins, now, verbose=args.verbose)
            for line in stale:
                sys.stderr.write(line + "\n")
            return 1 if stale else 0
        lines: list[str]
        if args.all:
            lines, failed = update_all(pins, now)
        else:
            lines = [update(pins, args.tool, args.version, now, license_reviewed=args.license_reviewed)]
        sys.stdout.writelines(line + "\n" for line in lines)
    except UpdateError as e:
        sys.stderr.write(f"*** {e}\n")
        return 1
    updated: str = tomlkit.dumps(pins)
    # Only write a change: binaries.toml is a uv cache key, so writing it rebuilds jetstream.
    if updated != PINS_PATH.read_text():
        PINS_PATH.write_text(updated)
    for line in failed:
        sys.stderr.write(f"*** {line}\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
