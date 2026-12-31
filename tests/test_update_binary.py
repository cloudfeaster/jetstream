"""Tests for bin/update-binary.py."""

import datetime as dt
import email.message
import hashlib
import importlib.machinery
import importlib.util
import io
import re
import types
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Final, NoReturn, TypedDict

import pytest
import tomlkit

_spec: importlib.machinery.ModuleSpec | None = importlib.util.spec_from_file_location("update_binary", Path(__file__).parent.parent / "bin" / "update-binary.py")
assert _spec is not None
assert _spec.loader is not None
update_binary: types.ModuleType = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(update_binary)

# The real functions, before the autouse fixtures fake them.
FETCH: Final[Callable[[str], tuple[str, str]]] = update_binary.fetch
FETCH_TEXT: Final[Callable[[str], str]] = update_binary.fetch_text
FETCH_SHA256: Final[Callable[[str], str]] = update_binary.fetch_sha256
FETCH_RAW: Final[Callable[[str], bytes]] = update_binary.fetch_raw

NOW: Final[dt.datetime] = dt.datetime(2026, 11, 17, tzinfo=dt.UTC)

PINS: Final[str] = """\
# A comment that must survive.

[tool]
repo = "owner/tool"
license = "MIT"
version = "1.0.0"
tag = "v{version}"
asset = "tool-{version}-{platform}.tar.gz"
member = "tool"
checksums = "SHA256SUMS"

[tool.platforms]
linux_x86_64 = { platform = "linux-amd64", sha256 = "old1" }
macosx_11_0_arm64 = { platform = "macos-arm64", sha256 = "old2" }
"""


class Release(TypedDict):
    """A GitHub release, as the GitHub API reports it."""

    tag_name: str
    published_at: str


def release(version: str, days_old: int) -> Release:
    """Return a GitHub release of tool ``version``, published ``days_old`` days before NOW."""
    return {"tag_name": f"v{version}", "published_at": (NOW - dt.timedelta(days=days_old)).isoformat()}


def sha256sums(version: str, linux: str = "new1", macos: str = "new2") -> str:
    """Return a checksums file for ``version``'s assets, in both of sha256sum's formats."""
    return f"{linux}  tool-{version}-linux-amd64.tar.gz\n{macos} *dist/tool-{version}-macos-arm64.tar.gz\n"


DOWNLOADS: Final[str] = "owner/tool/releases/download/v1.1.0"


@pytest.fixture(autouse=True)
def downloads(monkeypatch: pytest.MonkeyPatch) -> dict[str, str]:
    """Return what's on github.com, by URL after https://github.com/: 1.1.0's checksums, and for each asset, its SHA-256."""
    files: dict[str, str] = {
        f"{DOWNLOADS}/SHA256SUMS": sha256sums("1.1.0"),
        f"{DOWNLOADS}/tool-1.1.0-linux-amd64.tar.gz": "new1",
        f"{DOWNLOADS}/tool-1.1.0-macos-arm64.tar.gz": "new2",
    }

    def fake_get(path: str) -> str:
        if path not in files:
            msg: str = f"https://github.com/{path}: 404 Not Found"
            raise update_binary.UpdateError(msg)
        return files[path]

    monkeypatch.setattr(update_binary, "fetch_text", fake_get)
    monkeypatch.setattr(update_binary, "fetch_sha256", fake_get)
    return files


@pytest.fixture(autouse=True)
def licenses(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    """Return license files by their URL after https://raw.githubusercontent.com/: the same LICENSE in 1.0.0 and 1.1.0."""
    files: dict[str, bytes] = {"owner/tool/v1.0.0/LICENSE": b"MIT", "owner/tool/v1.1.0/LICENSE": b"MIT"}
    monkeypatch.setattr(update_binary, "fetch_raw", files.__getitem__)
    return files


@pytest.fixture
def latest(monkeypatch: pytest.MonkeyPatch) -> dict[str, Release]:
    """Return each repo's latest release on github.com's pages, and make any use of the API fail; owner/tool's is 1.1.0, past the cooldown."""
    releases: dict[str, Release] = {"owner/tool": release("1.1.0", days_old=8)}

    def no_api(path: str) -> NoReturn:
        pytest.fail(f"a bump used the GitHub API: {path}")

    monkeypatch.setattr(update_binary, "github_api", no_api)
    monkeypatch.setattr(update_binary, "latest_release_from_web", releases.__getitem__)
    return releases


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Return GitHub API responses by path, faked, with a 404 for any other path; each test repo is MIT."""
    responses: dict[str, object] = {f"repos/owner/{repo}": {"license": {"spdx_id": "MIT"}} for repo in ("tool", "other")}

    def fake_github_api(path: str) -> object:
        if path not in responses:
            msg: str = f"GitHub API {path}: 404 Not Found"
            raise update_binary.UpdateError(msg)
        return responses[path]

    monkeypatch.setattr(update_binary, "github_api", fake_github_api)
    return responses


@pytest.mark.usefixtures("latest")
def test_update_to_latest_keeps_comments_and_format() -> None:
    """Updating changes only the version and SHA-256s, keeping comments and layout, and doesn't use the API."""
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS)

    assert update_binary.update(pins, "tool", None, NOW) == "tool: 1.0.0 -> 1.1.0"
    assert tomlkit.dumps(pins) == (PINS.replace('version = "1.0.0"', 'version = "1.1.0"').replace("old1", "new1").replace("old2", "new2"))


def test_update_to_latest_respects_the_cooldown(latest: dict[str, Release]) -> None:
    """A latest release under 7 days old isn't taken."""
    latest["owner/tool"] = release("1.1.0", days_old=3)
    with pytest.raises(update_binary.UpdateError, match="under 7 days ago"):
        update_binary.update(tomlkit.parse(PINS), "tool", None, NOW)


def test_update_to_a_named_version_skips_the_cooldown(latest: dict[str, Release]) -> None:
    """A version named on the command line is pinned however new it is."""
    latest["owner/tool"] = release("1.1.0", days_old=0)
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS)
    assert update_binary.update(pins, "tool", "1.1.0", NOW) == "tool: 1.0.0 -> 1.1.0"
    assert pins["tool"]["platforms"]["linux_x86_64"]["sha256"] == "new1"


@pytest.mark.parametrize("missing", ["tool-1.1.0-linux-amd64.tar.gz", "SHA256SUMS"])
def test_update_fails_on_a_missing_asset(downloads: dict[str, str], missing: str) -> None:
    """A release without a pinned platform's asset, or the checksums file, is an error."""
    del downloads[f"{DOWNLOADS}/{missing}"]
    with pytest.raises(update_binary.UpdateError, match=re.escape(f"{missing}: 404 Not Found")):
        update_binary.update(tomlkit.parse(PINS), "tool", "1.1.0", NOW)


def test_update_fails_when_the_projects_checksum_differs(downloads: dict[str, str]) -> None:
    """The asset's SHA-256 must match the project's own checksums file."""
    downloads[f"{DOWNLOADS}/SHA256SUMS"] = sha256sums("1.1.0", macos="other")
    with pytest.raises(update_binary.UpdateError, match="its SHA-256 new2 doesn't match other in SHA256SUMS"):
        update_binary.update(tomlkit.parse(PINS), "tool", "1.1.0", NOW)


def test_update_fails_when_the_checksums_file_has_no_entry(downloads: dict[str, str]) -> None:
    """A checksums file must list every pinned asset."""
    downloads[f"{DOWNLOADS}/SHA256SUMS"] = "new1  tool-1.1.0-linux-amd64.tar.gz\n"
    with pytest.raises(update_binary.UpdateError, match=r"SHA256SUMS in release v1.1.0 has no entry for tool-1.1.0-macos-arm64"):
        update_binary.update(tomlkit.parse(PINS), "tool", "1.1.0", NOW)


def test_update_with_a_checksums_file_per_asset(downloads: dict[str, str]) -> None:
    """A checksums template naming ``{asset}`` reads one checksums file per asset."""
    del downloads[f"{DOWNLOADS}/SHA256SUMS"]
    for asset, sha256 in [("tool-1.1.0-linux-amd64.tar.gz", "new1"), ("tool-1.1.0-macos-arm64.tar.gz", "new2")]:
        downloads[f"{DOWNLOADS}/{asset}.sha256"] = f"{sha256}  {asset}\n"
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS.replace('"SHA256SUMS"', '"{asset}.sha256"'))
    assert update_binary.update(pins, "tool", "1.1.0", NOW) == "tool: 1.0.0 -> 1.1.0"


@pytest.mark.parametrize("license_file", [None, "COPYING"], ids=["default", "license-file"])
def test_update_fails_when_the_license_file_changes(licenses: dict[str, bytes], license_file: str | None) -> None:
    """A bump fails, naming the tool, if its license file (LICENSE, or the pin's license-file) changed, until it's been reviewed."""
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS)
    if license_file:
        pins["tool"]["license-file"] = license_file
    file: str = license_file or "LICENSE"
    licenses[f"owner/tool/v1.0.0/{file}"] = b"MIT"
    licenses[f"owner/tool/v1.1.0/{file}"] = b"BUSL"
    with pytest.raises(update_binary.UpdateError, match=re.escape(f"tool: its license file, {file}, differs between v1.0.0 and v1.1.0")):
        update_binary.update(pins, "tool", "1.1.0", NOW)
    assert pins["tool"]["version"] == "1.0.0"
    assert update_binary.update(pins, "tool", "1.1.0", NOW, license_reviewed=True) == "tool: 1.0.0 -> 1.1.0"


@pytest.mark.parametrize(
    ("version", "days_old", "updated"),
    [("1.0.0", 30, []), ("1.1.0", 3, []), ("1.1.0", 8, ["tool: 1.0.0 -> 1.1.0"])],
    ids=["current", "in-the-cooldown", "stale"],
)
def test_update_all_bumps_only_stale_pins(latest: dict[str, Release], version: str, days_old: int, updated: list[str]) -> None:
    """--all leaves a tool that's current, or whose latest release is in the cooldown, as it is."""
    latest["owner/tool"] = release(version, days_old)
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS)
    assert update_binary.update_all(pins, NOW) == (updated, [])
    assert (tomlkit.dumps(pins) != PINS) == bool(updated)


@pytest.mark.parametrize("failing", [True, False])
def test_all_writes_the_other_bumps_when_one_fails(latest: dict[str, Release], licenses: dict[str, bytes], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], *, failing: bool) -> None:
    """With --all, a tool that can't be bumped is reported and fails the command, but the others are still written."""
    latest["owner/other"] = release("1.1.0" if failing else "1.0.0", days_old=8)
    licenses.update({"owner/other/v1.0.0/LICENSE": b"MIT", "owner/other/v1.1.0/LICENSE": b"BUSL"})
    other: str = PINS.replace("[tool", "[other").replace("owner/tool", "owner/other").split("\n", 2)[2]
    path: Path = tmp_path / "binaries.toml"
    path.write_text(other + "\n" + PINS)
    monkeypatch.setattr(update_binary, "PINS_PATH", path)
    monkeypatch.setattr(update_binary, "is_past_cooldown", lambda *_args: True)  # main uses the real time
    assert update_binary.main(["--all"]) == int(failing)
    pins: tomlkit.TOMLDocument = tomlkit.parse(path.read_text())
    assert (pins["other"]["version"], pins["tool"]["version"]) == ("1.0.0", "1.1.0")
    out: str
    err: str
    out, err = capsys.readouterr()
    assert out == "tool: 1.0.0 -> 1.1.0\n"
    assert err.startswith("*** other: couldn't update: its license file, LICENSE, differs") == failing


@pytest.mark.parametrize("argv", [[], ["--check", "--all"], ["--all", "tool"], ["--all", "--license-reviewed"]])
def test_main_takes_one_mode(argv: list[str]) -> None:
    """--check, --all and a tool can't be combined, and only a tool can have its license reviewed."""
    with pytest.raises(SystemExit):
        update_binary.main(argv)


class Response(io.BytesIO):
    """A urlopen response with ``body``, that ended at ``url``."""

    def __init__(self, url: str, body: bytes) -> None:
        """Make a response from ``url`` with ``body``."""
        super().__init__(body)
        self.url: str = url

    def geturl(self) -> str:
        """Return the URL the request ended at, after any redirects."""
        return self.url


def test_fetch_text_gets_the_asset_from_github(monkeypatch: pytest.MonkeyPatch) -> None:
    """A release asset is fetched from https://github.com/, by its path there; fetch also says where it ended."""
    requested: list[str] = []

    def fake_urlopen(url: str, **_kwargs: object) -> Response:
        requested.append(url)
        return Response(url.replace("latest", "tag/v1.0.0"), b"abc  tool.tar.gz\n")

    monkeypatch.setattr(update_binary.urllib.request, "urlopen", fake_urlopen)
    assert FETCH_TEXT("owner/tool/releases/download/v1.0.0/SHA256SUMS") == "abc  tool.tar.gz\n"
    assert FETCH("owner/tool/releases/latest")[0] == "https://github.com/owner/tool/releases/tag/v1.0.0"
    assert requested == ["https://github.com/owner/tool/releases/download/v1.0.0/SHA256SUMS", "https://github.com/owner/tool/releases/latest"]


def test_fetch_sha256_and_fetch_raw(monkeypatch: pytest.MonkeyPatch) -> None:
    """An asset is hashed as it's downloaded from github.com, and a repo's file comes from raw.githubusercontent.com."""
    bodies: dict[str, bytes] = {"https://github.com/o/t/a.tar.gz": b"asset\xff", "https://raw.githubusercontent.com/o/t/v1/LICENSE": b"MIT"}
    monkeypatch.setattr(update_binary.urllib.request, "urlopen", lambda url, **_kwargs: Response(url, bodies[url]))
    assert FETCH_SHA256("o/t/a.tar.gz") == hashlib.sha256(b"asset\xff").hexdigest()
    assert FETCH_RAW("o/t/v1/LICENSE") == b"MIT"


@pytest.mark.parametrize(
    ("error", "why"),
    [(urllib.error.HTTPError("", 404, "Not Found", email.message.Message(), None), "404 Not Found"), (TimeoutError("timed out"), "timed out")],
    ids=["http", "timeout"],
)
def test_a_failed_download_names_its_url(monkeypatch: pytest.MonkeyPatch, error: OSError, why: str) -> None:
    """A download that's refused, or times out, is an UpdateError that names the URL."""

    def fail(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(update_binary.urllib.request, "urlopen", fail)
    with pytest.raises(update_binary.UpdateError, match=re.escape(f"https://github.com/o/t/a.tar.gz: {why}")):
        FETCH_SHA256("o/t/a.tar.gz")


def test_parse_checksums() -> None:
    """Text and binary-mode lines are read, hashes are lower-cased, paths are reduced to file names, and other lines are skipped."""
    assert update_binary.parse_checksums("ABC  a.tar.gz\ndef *dir/b.tar.gz\n\nnot-a-line\n") == {
        "a.tar.gz": "abc",
        "b.tar.gz": "def",
    }


def test_update_fails_on_unknown_tool() -> None:
    """Naming a tool that isn't in binaries.toml is an error."""
    with pytest.raises(update_binary.UpdateError, match="no tool nope"):
        update_binary.update(tomlkit.parse(PINS), "nope", None, NOW)


@pytest.mark.parametrize(
    ("latest", "days_old", "stale"),
    [
        ("1.0.0", 30, False),
        ("1.1.0", 3, False),  # still in the cooldown
        ("1.1.0", 8, True),
    ],
)
def test_check(api: dict[str, object], latest: str, days_old: int, *, stale: bool) -> None:
    """A pin is stale only when a newer release is past the cooldown."""
    api["repos/owner/tool/releases/latest"] = release(latest, days_old)
    assert bool(update_binary.check(tomlkit.parse(PINS), NOW)) == stale


@pytest.mark.parametrize(
    ("latest", "days_old", "report"),
    [
        ("1.0.0", 30, "tool: pinned 1.0.0; latest 1.0.0 (2026-10-18): up to date"),
        ("1.1.0", 3, "tool: pinned 1.0.0; latest 1.1.0 (2026-11-14): in the cooldown until 2026-11-21, so 1.0.0 stays"),
        ("1.1.0", 8, "tool: pinned 1.0.0; latest 1.1.0 (2026-11-09): needs updating"),
    ],
)
def test_check_verbose_reports_each_tool(
    api: dict[str, object],
    capsys: pytest.CaptureFixture[str],
    latest: str,
    days_old: int,
    report: str,
) -> None:
    """With verbose, each tool's pinned and latest versions are printed, with what that means."""
    api["repos/owner/tool/releases/latest"] = release(latest, days_old)
    update_binary.check(tomlkit.parse(PINS), NOW, verbose=True)
    assert capsys.readouterr().out == report + "\n"


def test_check_is_quiet_by_default(api: dict[str, object], capsys: pytest.CaptureFixture[str]) -> None:
    """Without verbose, check prints nothing."""
    api["repos/owner/tool/releases/latest"] = release("1.0.0", 30)
    update_binary.check(tomlkit.parse(PINS), NOW)
    assert capsys.readouterr().out == ""


def test_check_reports_every_tool_even_when_one_fails(api: dict[str, object], capsys: pytest.CaptureFixture[str]) -> None:
    """A tool that can't be checked is reported, and the other tools are still checked."""
    pins: str = PINS + PINS.replace("[tool", "[other").replace("owner/tool", "owner/other").split("\n", 2)[2]
    api["repos/owner/other/releases/latest"] = release("1.0.0", 30)  # owner/tool isn't there: a 404
    problems: list[str] = update_binary.check(tomlkit.parse(pins), NOW, verbose=True)
    assert problems == ["tool: couldn't check: GitHub API repos/owner/tool/releases/latest: 404 Not Found"]
    assert capsys.readouterr().out == ("tool: couldn't check: GitHub API repos/owner/tool/releases/latest: 404 Not Found\nother: pinned 1.0.0; latest 1.0.0 (2026-10-18): up to date\n")


def test_check_reports_every_tool_even_when_one_has_an_unexpected_tag(api: dict[str, object]) -> None:
    """A release tag that doesn't match its tool's template is reported, and the other tools are still checked."""
    pins: str = PINS + PINS.replace("[tool", "[other").replace("owner/tool", "owner/other").split("\n", 2)[2]
    odd: Release = release("1.1.0", 30)
    odd["tag_name"] = "nightly"
    api["repos/owner/tool/releases/latest"] = odd
    api["repos/owner/other/releases/latest"] = release("1.1.0", 30)
    problems: list[str] = update_binary.check(tomlkit.parse(pins), NOW)
    assert problems[0].startswith("tool: couldn't check: release tag nightly doesn't match ")
    assert problems[1].startswith("other 1.0.0 is outdated: 1.1.0 was released ")


@pytest.mark.parametrize(
    ("reported", "github_license", "problem"),
    [
        ("MIT", None, None),
        ("GPL-3.0", None, "tool: GitHub reports the license GPL-3.0, not MIT; review it, and update its license in binaries.toml"),
        (None, None, "tool: GitHub reports the license none, not MIT; review it, and update its license in binaries.toml"),
        ("NOASSERTION", "NOASSERTION", None),
        ("MIT", "NOASSERTION", "tool: GitHub reports the license MIT, not NOASSERTION; review it, and update its license in binaries.toml"),
    ],
)
def test_check_fails_when_the_license_changes(api: dict[str, object], reported: str | None, github_license: str | None, problem: str | None) -> None:
    """--check fails when GitHub's license for a tool's repo isn't the one recorded, or its github-license where GitHub can't tell."""
    api["repos/owner/tool/releases/latest"] = release("1.0.0", 30)
    api["repos/owner/tool"] = {"license": {"spdx_id": reported} if reported else None}
    pins: tomlkit.TOMLDocument = tomlkit.parse(PINS)
    if github_license:
        pins["tool"]["github-license"] = github_license
    assert update_binary.check(pins, NOW) == ([problem] if problem else [])


def http_error(code: int, reason: str, body: bytes, headers: dict[str, str]) -> urllib.error.HTTPError:
    """Return an HTTPError from the GitHub API with ``body`` and ``headers``."""
    message: email.message.Message = email.message.Message()
    for name, value in headers.items():
        message[name] = value
    return urllib.error.HTTPError("https://api.github.com/x", code, reason, message, io.BytesIO(body))


@pytest.mark.parametrize(
    ("error", "expected"),
    [
        (
            http_error(403, "Forbidden", b'{"message": "API rate limit exceeded for installation."}', {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1795395600"}),
            "GitHub API x: 403 Forbidden: API rate limit exceeded for installation. (rate limit: 0 requests left, resets 2026-11-23 01:00 UTC)",
        ),
        (
            http_error(403, "Forbidden", b'{"message": "You have exceeded a secondary rate limit."}', {"x-ratelimit-remaining": "990", "retry-after": "60"}),
            "GitHub API x: 403 Forbidden: You have exceeded a secondary rate limit. (rate limit: 990 requests left, retry after 60s)",
        ),
        (http_error(403, "Forbidden", b"<html>not JSON</html>", {}), "GitHub API x: 403 Forbidden"),
    ],
)
def test_github_api_errors_say_why(monkeypatch: pytest.MonkeyPatch, error: urllib.error.HTTPError, expected: str) -> None:
    """An API error adds GitHub's message and the rate-limit headers, and copes with a body that isn't JSON."""

    def refuse(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(update_binary.urllib.request, "urlopen", refuse)
    with pytest.raises(update_binary.UpdateError) as raised:
        update_binary.github_api("x")
    assert str(raised.value) == expected


@pytest.mark.parametrize("error", [urllib.error.URLError("timed out"), TimeoutError("timed out")], ids=["connecting", "reading"])
def test_a_github_api_timeout_is_one_line(monkeypatch: pytest.MonkeyPatch, error: OSError) -> None:
    """A timeout while connecting is a URLError, and one while waiting for the response a plain TimeoutError; both are an UpdateError."""

    def fail(*_args: object, **_kwargs: object) -> NoReturn:
        raise error

    monkeypatch.setattr(update_binary.urllib.request, "urlopen", fail)
    with pytest.raises(update_binary.UpdateError, match=r"^GitHub API x: timed out$"):
        update_binary.github_api("x")


IP_ALLOW_LIST: Final[bytes] = b'{"message": "Although you appear to have the correct authorization credentials, the `owner` organization has an IP allow list enabled, and your IP address is not permitted to access this resource."}'


@pytest.mark.parametrize(
    ("body", "allow_list"),
    [
        (IP_ALLOW_LIST, True),
        (b'{"message": "API rate limit exceeded for installation."}', False),
    ],
)
def test_github_api_tells_an_ip_allow_list_from_other_refusals(monkeypatch: pytest.MonkeyPatch, body: bytes, *, allow_list: bool) -> None:
    """An IP allow list's refusal of GITHUB_TOKEN is an AllowListError; another 403 is an UpdateError; neither is retried."""
    monkeypatch.setenv("GITHUB_TOKEN", "a-token")
    sent: list[str | None] = []  # each request's Authorization header

    def fake_urlopen(request: urllib.request.Request, **_kwargs: object) -> io.BytesIO:
        sent.append(request.get_header("Authorization"))
        raise http_error(403, "Forbidden", body, {"x-ratelimit-remaining": "4976"})

    monkeypatch.setattr(update_binary.urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(update_binary.UpdateError) as raised:
        update_binary.github_api("x")
    assert isinstance(raised.value, update_binary.AllowListError) is allow_list
    assert sent == ["Bearer a-token"]


ATOM: Final[str] = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <id>tag:github.com,2008:https://github.com/owner/tool/releases</id>
  <updated>2026-11-10T00:00:00Z</updated>
  <entry>
    <id>tag:github.com,2008:Repository/123/v1.2.0-rc.1</id>
    <updated>2026-11-15T00:00:00Z</updated>
  </entry>
  <entry>
    <id>tag:github.com,2008:Repository/123/v1.1.0</id>
    <updated>2026-11-09T00:00:00Z</updated>
    <title>v1.1.0</title>
  </entry>
</feed>
"""


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch, downloads: dict[str, str]) -> dict[str, str]:
    """Fake github.com's pages: /releases/latest redirects to the URL this returns, by repo, and /releases.atom is ATOM."""
    latest: dict[str, str] = {"owner/tool": "https://github.com/owner/tool/releases/tag/v1.1.0"}
    downloads["owner/tool/releases.atom"] = ATOM

    def fake_fetch(path: str) -> tuple[str, str]:
        return latest[path.removesuffix("/releases/latest")], "<html></html>"

    monkeypatch.setattr(update_binary, "fetch", fake_fetch)
    return latest


@pytest.mark.parametrize(
    ("url", "result"),
    [
        ("https://github.com/owner/tool/releases/tag/v1.1.0", {"tag_name": "v1.1.0", "published_at": "2026-11-09T00:00:00Z"}),
        ("https://github.com/new-owner/tool/releases/tag/v1.1.0", {"tag_name": "v1.1.0", "published_at": "2026-11-09T00:00:00Z"}),
        ("https://github.com/owner/tool/releases", "went to https://github.com/owner/tool/releases, not a release"),
        ("https://github.com/owner/tool/releases/tag/v0.9.0", "releases.atom has no release v0.9.0"),
    ],
    ids=["latest", "renamed-repo", "no-release", "not-in-the-feed"],
)
def test_latest_release_from_web(web: dict[str, str], url: str, result: dict[str, str] | str) -> None:
    """The tag is where /releases/latest redirects, under the repo's new name if it moved; the date is that tag's in releases.atom, not the newest entry's."""
    web["owner/tool"] = url
    if isinstance(result, dict):
        assert update_binary.latest_release_from_web("owner/tool") == result
    else:
        with pytest.raises(update_binary.UpdateError, match=re.escape(result)):
            update_binary.latest_release_from_web("owner/tool")


@pytest.mark.usefixtures("web")
def test_check_reads_the_web_when_an_ip_allow_list_refuses_the_api(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:
    """When the API refuses GITHUB_TOKEN for an IP allow list, the release comes from github.com, its cooldown still applies, and the license isn't compared."""

    def refuse(path: str) -> NoReturn:
        msg: str = f"GitHub API {path}: 403 Forbidden: ... IP allow list ..."
        raise update_binary.AllowListError(msg)

    monkeypatch.setattr(update_binary, "github_api", refuse)
    assert update_binary.check(tomlkit.parse(PINS), NOW, verbose=True) == ["tool 1.0.0 is outdated: 1.1.0 was released 2026-11-09; run bin/update-binary.py tool"]
    assert capsys.readouterr().out == "tool: pinned 1.0.0; latest 1.1.0 (2026-11-09): needs updating; license not compared, as the org's IP allow list refuses the API here, so bumping it compares it\n"
    assert update_binary.check(tomlkit.parse(PINS), NOW - dt.timedelta(days=2)) == []  # in the cooldown


def test_version_from_tag() -> None:
    """The version is read from a tag using the pin's template, and a tag that doesn't match is an error."""
    assert update_binary.version_from_tag("v{version}", "v1.2.3") == "1.2.3"
    assert update_binary.version_from_tag("{version}", "1.2.3") == "1.2.3"
    with pytest.raises(update_binary.UpdateError):
        update_binary.version_from_tag("v{version}", "release-1.2.3")
