<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# Development environment

Every Cloudfeaster repo is set up the same way, by [jetstream](https://github.com/cloudfeaster/jetstream). The only thing you install yourself is [uv](https://docs.astral.sh/uv/) (and Node, for a website).

## Setting up

```bash
source cfg4dev.sh
```

`cfg4dev.sh`:

1. updates uv (`uv self update`);
1. runs `uv sync`, which builds `.venv` and installs the repo's dependencies, jetstream, and every tool jetstream pins, including the downloaded binaries, into `.venv/bin`;
1. activates `.venv`, so the tools are on `PATH`;
1. runs `jetstream sync`, and `uv sync` again if that changed `pyproject.toml`;
1. on Debian or Ubuntu, says which of the repo's [system packages](#system-packages) aren't installed;
1. runs `pre-commit install`, for the `pre-commit` git hook;
1. sources `cfg4dev.local.sh`, if the repo has one, for the repo's own setup.

If `uv sync` fails, it skips the rest; if another step fails, the rest still run. Either way, it returns 1. Run it again whenever you like; it only changes what's out of date. In VS Code, every new terminal runs it for you (`.vscode/terminal-init.sh`). CI doesn't use it: the `jetstream-lint.yaml` workflow runs `uv sync --locked` itself.

## Python version

jetstream supports more than one Python version at a time, now 3.13, 3.14 and 3.15, so each repo moves to a new one when its dependencies are ready. `requires-python` in `pyproject.toml` says which the repo is on:

```toml
[project]
requires-python = "==3.15.*"
```

It's one of:

- **one version**, such as `==3.15.*`: right for most repos, such as an app or a website, which only ever runs on one;
- **a range**, such as `>=3.13,<3.16`: for a package that others install on different versions. It names its upper limit, and is written exactly like that, without spaces.

`jetstream sync` leaves any of these as it is, and replaces anything else with the newest version. `jetstream lint` runs every check on each version `requires-python` allows, and passes only if they all pass. Locally, the hooks run only on the version `.venv` has; `uv sync --python 3.13` switches it. `jetstream python-versions` prints the list.

To move a repo to another version, change `requires-python`, run `source cfg4dev.sh`, which locks the dependencies again and rebuilds `.venv` if it has to, and commit `pyproject.toml` and `uv.lock`.

A later jetstream release drops the oldest version. A repo that still allows it can't take that release, or any after it: its `jetstream-update.yaml` workflow fails until the repo stops allowing it, in a pull request of its own.

## System packages

A repo whose code or tests run a program that isn't a Python package, such as ExifTool, lists its Debian/Ubuntu package in `pyproject.toml`:

```toml
[tool.jetstream]
apt-packages = ["libimage-exiftool-perl"]
```

The `jetstream-lint.yaml` workflow installs them with `apt-get`, before the hooks, so the tests that need them can run. On Debian or Ubuntu, `cfg4dev.sh` names any that aren't installed, with the command to install them, and returns 1. Elsewhere, install the program another way, such as with Homebrew on macOS.

Each name must be a Debian package name, so `jetstream check` fails on anything else, and a name can't carry anything else to the shell that installs it. `jetstream apt-packages` prints the list.

A program that isn't an apt package, such as a pinned release downloaded from its publisher, goes in `cfg4dev.local.sh`, the repo's own setup. CI doesn't run that.

## jetstream sync and jetstream check

`jetstream sync` writes the files jetstream owns into the repo, from the packs in `pyproject.toml`'s `[tool.jetstream] packs` and the jetstream release the repo pins. `jetstream check` fails, naming each file, if the repo differs from what `sync` would write. It runs as a pre-commit hook and in CI, so a change to a file jetstream owns can't merge.

`jetstream check` also fails if the repo has a config file that makes a tool ignore what jetstream sets in `pyproject.toml`, such as a `pytest.ini`, a `.coveragerc`, a `setup.cfg` with `[coverage:...]` sections, or a `ruff.toml` in any folder with Python files, or a `.gitleaks.toml`, which replaces gitleaks' own rules. Put the repo's settings for these tools in the root's `pyproject.toml`, next to jetstream's. A folder of SQL can have a sqlfluff config of its own, such as a `.sqlfluff` with another `dialect`, as long as it doesn't change a key jetstream sets.

To change one of those files, change it in jetstream, then bump the repo's jetstream pin and run `jetstream sync`.

## The four kinds of files

| Kind | Examples | Who changes it |
|---|---|---|
| **Owned by jetstream** | `cfg4dev.sh`, `.pre-commit-config.yaml`, the tool configs (`mado.toml`, `.yamllint`, `.shellcheckrc`, `.trivy.yaml`, `.jsonlintignore`), `.vscode/`'s `settings.json`, `terminal-init.sh` and `.gitignore`, `.claude/settings.json`, `.claude/skills/jetstream-*/`, `.github/dependabot.yml`, `.github/workflows/jetstream-*.yaml`, `.jetstream/docs/` and `.jetstream/trivyignore` | jetstream; `sync` writes them, `check` enforces them |
| **Owned by the repo** | `cfg4dev.local.sh`, `.trivyignore`, `.gitleaksignore`, `CONTRIBUTING.md`, `CLAUDE.md`, and the repo's own workflows | the repo |
| **A jetstream block in a repo's file** | `.gitignore`, between `# >>> jetstream` and `# <<< jetstream` | jetstream inside the block, the repo outside it |
| **Both set values** | `pyproject.toml` | jetstream sets certain keys, such as `[tool.uv] exclude-newer`, and `requires-python` to one of [a few values](#python-version), and the repo owns every other key, including keys it adds to jetstream's tables; `sync` deletes a key or table jetstream used to set and no longer does, such as a tool's table once jetstream stops running the tool |

jetstream owns `.github/workflows/jetstream-*.yaml`, `.claude/skills/jetstream-*/` and `.jetstream/docs/` outright: `sync` deletes any file there that the release doesn't write. The repo's own Claude Code skills go in `.claude/skills/` under any other name.

## The checks

The pre-commit hooks, which CI also runs (`pre-commit run --all-files`), all call tools in `.venv/bin`:

| Hook | What it checks |
|---|---|
| `jetstream-check` | the files jetstream owns are what it writes |
| `no-commit-to-branch` | you aren't committing on `main` |
| `forbid-file-types` | no data files, such as PDFs, spreadsheets, CSVs and databases, are tracked or in the git history (see [Data files](#data-files)) |
| `lockfile` | `uv.lock` matches `pyproject.toml` |
| `yamllint`, `json-lint`, `mado`, `shellcheck` | YAML, JSON ([json.md](json.md)), Markdown ([markdown.md](markdown.md)) and shell scripts |
| `shfmt` | how shell scripts are formatted: 4-space indents and indented `case` items; it shows a diff, and `run-shfmt.sh --write` rewrites the scripts to match |
| `sqlfluff` | SQL (`*.sql`, and `*.sql.j2` Jinja templates), with jetstream's `[tool.sqlfluff]` keys; the repo sets `[tool.sqlfluff.core] dialect`, and the values its templates need in `[tool.sqlfluff.templater.jinja.context]` |
| `zizmor` | GitHub Actions workflows ([github-actions.md](github-actions.md)) |
| `check-svg` | diagrams match their D2 sources ([diagrams.md](diagrams.md)) |
| `gitleaks` | no secrets in the git history or the staged changes; a false positive goes in `.gitleaksignore` |
| `trivy` | no known vulnerabilities in the lockfiles (see [Vulnerabilities](#vulnerabilities)) |
| `unit-tests` | the repo's tests pass (pytest, leaving out those marked `integration`); with the python pack, under coverage too (see its `python.md`) |
| `integration-tests` | the repo's tests marked `integration` pass, leaving out those also marked `gpu` where there's no GPU (see below); it runs last of core's hooks |

To run them all, as CI does:

```bash
pre-commit run --all-files
```

A repo can't add hooks. It adds a check by adding a test, which the `unit-tests` hook runs.

A slow test, such as one that needs the network, is marked `@pytest.mark.integration`. The `unit-tests` hook leaves those out, and the `integration-tests` hook runs them, with `run-integration-tests.sh`, which you can also run yourself. So a commit takes as long as the repo's integration tests, on top of the other hooks. They run in parallel, in a [pytest-xdist](https://pytest-xdist.readthedocs.io/) worker for each CPU, so each test must use its own files (`tmp_path`), not a shared path, and anything a test downloads into a shared place must be safe to download from several workers at once. The hook shows how long each test took, even when it passes.

A test that's only practical with a GPU, such as one that runs an ML model on real photos, is marked `@pytest.mark.gpu` as well as `integration`. Mark it because it's slow without a GPU, not just because it uses a model: a test that runs a model on a tiny blank image takes a few seconds on a CPU, and stays unmarked. `run-integration-tests.sh` runs the `gpu` tests only where `nvidia-smi -L` sees an Nvidia GPU. Elsewhere, such as on GitHub's runners, it leaves them out and says so (`no GPU found`), so a broken driver can't quietly skip the tests that matter most. Any other GPU counts as none. The `gpu` tests all run in one worker, one at a time, so they don't run each other out of GPU memory, while the other tests run in the rest. An unmarked test that uses the GPU can still run at the same time as one of them.

After the hooks, the `jetstream-lint.yaml` workflow builds what each pack builds, and checks the result, such as the python pack's wheel and the website pack's site (see each pack's docs), since `jetstream lint` is the one check a pull request must pass.

## Data files

The `forbid-file-types` hook fails if git tracks a data file, or a commit in the branch's history ever added or changed one, because one can hold real customer or account data, or belong to a published dataset ([licensing.md](licensing.md#third-party-data)). In every repo, it forbids `*.pdf`, `*.db`, `*.sqlite`, `*.sqlite3`, `*.xlsx`, `*.xls`, `*.ods`, `*.csv` and `*.parquet`, in any folder and whatever their case. A repo can add to that list, and allow files by path, but can't take a type off it:

```toml
[tool.jetstream.forbid-file-types]
extend = ["*.feather"]              # also forbidden in this repo
allow = ["tests/fixtures/*.csv"]    # exceptions, by path
```

- **`extend`** takes globs that match a file's name, as jetstream's do. If other repos should forbid the type too, open a jetstream issue as well.
- **`allow`** takes globs that match a file's whole path from the repo's root, upper and lower case included, whichever list its type is on. `*` stays within one folder, and `**` is any number of them: `tests/**/*.csv`. Allow only files that are safe to publish, such as made-up test fixtures.

Both apply to the history too. `jetstream check` fails on any other key but `history` (below), or a value that isn't a list of globs.

### Data files in the history

Deleting a data file leaves it in the commits that had it, where anyone who can clone the repo can still get it. So the hook names each commit and path until one of these is done:

- **The commits are only on your branch**: take the file out of them, such as with `git rebase -i`, and force-push the branch. GitHub may keep the old commits of a pull request, so treat real data that was pushed as exposed.
- **They're on `main`, and the file holds real data**, such as anything about a person, an account or a customer: rewrite the history, which takes an org owner. It changes SHAs, removes signatures and makes everyone clone again, and it can't take back copies people already have, so read [rewriting-history.md](rewriting-history.md) first: it has the implications and the steps.
- **They're on `main`, and the file is harmless**: add an exception. Use these sparingly: an exception records that someone read the file and why it can stay, and removes nothing.

```toml
[[tool.jetstream.forbid-file-types.history]]
commit = "0123456789abcdef0123456789abcdef01234567"
path = "data/sample.csv"
reason = "made-up data; reviewed 2026-12-27"
```

An exception covers one path in one commit, by its full SHA, so a file that several commits changed needs one for each, and a new file at the same path still fails. All three keys are needed. Don't use `allow` for a deleted file, since that would let a new one in. Don't except a commit that's only on your branch either: a squash merge gives it a new SHA.

## Vulnerabilities

The `trivy` hook scans the lockfiles at every commit, and the `jetstream-nightly-sca.yaml` workflow scans them every night, so a new advisory fails without anyone pushing. GitHub emails a failed run to whoever last changed the workflow's schedule, usually whoever committed the `jetstream sync` that wrote it.

A finding is fixed by whoever owns the vulnerable package. `uv tree --invert --package <name>` shows why it's there.

- **Only jetstream's tools need it** (every path leads to `cloudfeaster-jetstream`): jetstream fixes it, or adds a temporary exception to `.jetstream/trivyignore`, in a release. The repo doesn't ignore it, so its scans keep failing until it takes that release. Close any Dependabot pull request that bumps one of jetstream's dependencies.
- **The repo's own dependencies need it**: the repo upgrades or pins them, or, if no fixed version can be used yet, adds a temporary exception to `.trivyignore`.

An exception expires 7 days out, so it's reviewed again: `CVE-2026-12345 exp:2026-12-01  # why, and when to look again`.

Dependabot doesn't read the exception files, so the `jetstream-sync-dependabot-alerts.yaml` workflow dismisses the alerts for accepted vulnerabilities, and reopens them once their exceptions go. It runs as a GitHub App, which an org owner sets up once: see [dependabot-alerts.md](dependabot-alerts.md).

Once trivy no longer finds what an exception in `.trivyignore` is for, the nightly `jetstream-prune-trivyignore.yaml` workflow opens a pull request that removes it, rather than leaving it until its date (`run-prune-trivyignore.sh`). It keeps one pull request, on the `jetstream/prune-trivyignore` branch, so don't push to that. In an org that hasn't set up the [jetstream update App](jetstream-update.md), it fails instead, naming the exception.

In Claude Code, `/jetstream-patch-vuln <ID>` works through a finding this way.
