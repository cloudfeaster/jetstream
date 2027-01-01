# Contributing to jetstream

Thanks for helping. jetstream provides the engineering capabilities that every Cloudfeaster project builds on ([README.md](README.md)). A change here reaches every repo that uses it, so changes are reviewed with that in mind.

## Before you start

- **Keep it generic.** jetstream is public, and private, public and spun-out repos alike install it. Don't add secrets, client names, internal hostnames or anything specific to one project.
- **Open an issue first** for anything bigger than a small fix, so the approach can be agreed before you write code.

## Development environment

You need [uv](https://docs.astral.sh/uv/), and [Node](https://nodejs.org/) for the website pack's tests, at the major version in `.nvmrc`. That's the website pack's `.nvmrc` (a symlink to `src/jetstream/files/website/.nvmrc`), so jetstream's tests and CI use the Node the sites do. Then:

```bash
source cfg4dev.sh
pytest
```

`cfg4dev.sh` installs jetstream from your working tree into `.venv`, so you develop against your own changes.

`cfg4dev.sh` and the checks are described in [dev-environment.md](.jetstream/docs/core/dev-environment.md).

`tests/test_pack_matrix.py` starts a new repo with every combination of packs that has starters, using your working tree as the release it pins, and checks that it passes `jetstream check`, every hook, and the builds and checks `jetstream lint` runs for its packs. It's an integration test, so the `integration-tests` hook runs it at every commit, and `jetstream lint` on every pull request. To run it yourself: `pytest -m integration tests/test_pack_matrix.py`.

The tests that run Lighthouse are slow, so `jetstream lint` skips them. The `Lighthouse` workflow (`.github/workflows/lighthouse.yaml`) runs them every night, and on a pull request that changes Lighthouse's files. They need Google's Chrome; to run them yourself: `JETSTREAM_LIGHTHOUSE=1 pytest -m integration`.

`jetstream lint` only runs on Linux, so the `macOS` workflow (`.github/workflows/macos.yaml`) runs the unit and integration tests on macOS, on every pull request. Its Bash is 3.2, and its `sed`, `mktemp` and the like are BSD's, so a script can pass on Linux and fail there. It isn't a required check, so look at it before you merge.

## How the repo is organized

This repo is both jetstream's source and a repo that uses jetstream, so it has two folders with similar names:

- **`src/jetstream/`** is the source: the `jetstream` command, and the files it ships to other repos.
- **`.jetstream/`** is output: `jetstream sync` writes it here, as it does in every repo that uses jetstream, from the packs in `pyproject.toml`'s `[tool.jetstream] packs`.

`.jetstream/` isn't the only output. `jetstream sync` also writes files such as `cfg4dev.sh`, `mado.toml`, `.pre-commit-config.yaml`, `.github/workflows/jetstream-*.yaml` and `.claude/skills/jetstream-*/` ([the full list](.jetstream/docs/core/dev-environment.md#the-four-kinds-of-files)). To change one, edit its source in `src/jetstream/`, run `jetstream sync`, and commit both. The `jetstream-check` hook fails if they don't match.

In `src/jetstream/`:

| Path | What it holds |
|---|---|
| `*.py` | the `jetstream` command, and the code behind the checks |
| `files/<pack>/` | files `jetstream sync` copies as they are |
| `parts/<pack>/` | parts of files that `jetstream sync` combines across packs, such as `.pre-commit-config.yaml` |
| `docs/<pack>/` | docs `jetstream sync` copies to `.jetstream/docs/<pack>/` |
| `starters/<pack>/` | templates of the files `jetstream new-repo` writes, which the new repo then owns |
| `bin/<pack>/` | the `run-*.sh` scripts, installed into `.venv/bin` |
| `node/` | the website pack's pinned Node tools |

The package is in `src/`, rather than at the root, so that Python can only import it once it's installed, and to keep what ships apart from what doesn't: `tests/`, `bin/` (scripts for maintaining jetstream) and `hatch_build.py` (the build hook, which adds the binaries pinned in `binaries.toml`).

## Design decisions

jetstream is deliberately strict. Each choice has a cost, which we accept:

| Decision | Why | What it costs |
|---|---|---|
| **A repo takes a whole release or none of it.** Only jetstream bumps a tool. | Tools and their configuration are tested together, and move together. | One bad tool upgrade holds up everything else in the release. |
| **Repos don't edit jetstream's files or settings.** Every other file and key belongs to the repo. | Every repo works the same way, so what a person or agent learns in one applies in the next. | A change one repo wants has to suit them all. |
| **Drift fails CI.** `jetstream check` fails when a repo differs from what its release would write. | A standard that isn't checked stops being one. | Even a harmless local tweak blocks a merge. |
| **The same checks run locally and in CI.** | A problem shows up at the commit, when it's cheapest to fix. | Commits are slower, because they run the tests too. |
| **New versions wait 7 days.** | A compromised release is usually pulled before then. | Fixes arrive later, unless someone makes an exception. |
| **jetstream is published only as source.** | It can use the best development tools whatever their open-source license ([below](#how-jetstream-is-distributed)). | Each machine downloads the tools and builds jetstream itself. |

## Making a change

Follow [dev-workflow.md](.jetstream/docs/core/dev-workflow.md): branch, commit signed, open a draft pull request, and squash-merge once `jetstream lint` passes. Commit messages are [Conventional Commits](https://www.conventionalcommits.org/) (`feat: ...`, `fix: ...`, `docs: ...`); releases and `CHANGELOG.md` are generated from them (see [Releasing](#releasing)).

## Keeping the binary tools current

Dependabot keeps jetstream's Python dependencies and actions current, but it can't see the binary tools pinned in `binaries.toml`. The `binary pins` workflow bumps them instead: every night, it runs `bin/update-binary-pins.sh`, which bumps each tool that's behind a release at least 7 days old, and opens one `fix:` pull request for them all, on the `binary-pins/update` branch, or updates the open one. Review it like a Dependabot one: a new mado or gitleaks can add rules that fail `jetstream lint`. Don't push to the branch, since the workflow resets it. Once there's nothing to bump, it closes the pull request. It runs as the jetstream update App, as `jetstream-update.yaml` does, so the pull request's author is that App.

To bump one by hand:

```bash
bin/update-binary.py <tool>             # its latest release past the cooldown
bin/update-binary.py <tool> <version>   # a named version, even inside the cooldown
```

It updates the version and every platform's SHA-256 in `binaries.toml`, after downloading each asset and checking its hash against the checksums file the project publishes. Commit it as a `fix:`, so the bump is released. `bin/update-binary.py --check --verbose` reports every pin without changing any.

A bump fails if the tool's license file differs between the pinned version and the new one, and the workflow then fails every night, naming the tool, though it still bumps the others. Read the new file: a new year in a copyright notice is harmless, but a new license has to be one licensing.md allows for a development tool, and goes in the pin's `license`. Then bump it by hand, with the command the failure gives, which ends in `--license-reviewed`.

## Keeping the Node tools current

The website pack's Node tools, `@astrojs/check` and Lighthouse CI, are in `src/jetstream/node/astro-check/` and `src/jetstream/node/lighthouse/`: each one's `package.json` and `package-lock.json` ship in the wheel, and `run-install-node-tool.sh` installs it into `.venv` with `npm ci`. Dependabot updates them, through npm entries only jetstream's `dependabot.yml` has (jetstream's own pack, `parts/jetstream/`, which `jetstream sync` adds when the project is jetstream). To change one by hand, in its folder, such as Lighthouse CI's:

```bash
npm install --package-lock-only --ignore-scripts --min-release-age=7 --save-exact @lhci/cli@<version>
```

TypeScript isn't in `astro-check/package.json`: it's `@astrojs/check`'s peer dependency, so npm picks the newest one it supports, and `package-lock.json` pins it. To take a newer one, in that folder:

```bash
npm update --package-lock-only --ignore-scripts --min-release-age=7 typescript
```

In `lighthouse/`, `overrides` replaces Sentry's CLI (`sentry`), which Lighthouse's error reporting brings in, with an empty package of jetstream's own (`stubs/sentry/`): its license, FSL-1.1-Apache-2.0, isn't open source. A package that does the same in future goes the same way, or Lighthouse CI waits.

## Keeping the actions current

Dependabot updates the actions in the workflows jetstream ships (`src/jetstream/files/<pack>/.github/workflows/`, `src/jetstream/parts/core/nightly-sca.yaml` and `src/jetstream/parts/core/harden-runner.yaml`) and in `.github/workflows/`, changing every folder in the same pull request (one for the minor and patch upgrades, and one for each action's major upgrade), so the sources and the copies `jetstream sync` writes stay the same. Its entry, in jetstream's own pack, names each folder; a test fails if one is missing. Other repos get updates only for their own workflows (`parts/actions/`).

## Keeping a new website's versions current

`src/jetstream/starters/website/package.json` pins the npm packages a new site starts on. Dependabot updates them, through another npm entry in jetstream's own pack, and the pack matrix tests each update. There's no `package-lock.json`: a new site writes its own.

## Keeping the uv floor current

Every repo gets its uv floor from core's `[tool.uv] required-version` (`src/jetstream/parts/core/pyproject.toml`). It's a floor (`>=`), not a pin: uv refuses to run below it, locally and in CI (`astral-sh/setup-uv` reads it), and `cfg4dev.sh`'s `uv self update` keeps everyone above it without anyone bumping a pin.

It has a ceiling too. Dependabot runs `uv lock` with the uv in [dependabot-core's uv Dockerfile](https://github.com/dependabot/dependabot-core/blob/main/uv/Dockerfile), so a floor above that uv makes every Dependabot uv update fail. The `uv floor` workflow checks every night, and changes the floor when it:

- is above Dependabot's uv: it's lowered to Dependabot's uv;
- is a minor version or more behind Dependabot's uv (0.13.x when Dependabot is on 0.14.y): it's raised to Dependabot's uv. Within a minor version it can lag, so a floor bump, which every repo takes in a release, comes a few times a year rather than with every uv release.

It runs `bin/update-uv-floor.sh`, which opens one `fix:` pull request, on the `uv-floor/update` branch, or updates the open one, and closes it once there's nothing to change, as `binary pins` does ([github-actions.md](.jetstream/docs/core/github-actions.md#scheduled-workflows) has the rule both follow). Before merging it, check that Dependabot already runs the new uv, as the pull request says how to: the Dockerfile can be ahead of what GitHub runs. The workflow fails only if it can't tell which uv the Dockerfile has.

To change the floor by hand, run `bin/check-uv-floor.py --write`, or edit `required-version` in core's part, then run `jetstream sync` (jetstream's own `pyproject.toml` has the same key) and `uv lock`, and commit it as a `fix:`, so it's released. `bin/check-uv-floor.py --verbose` reports both versions without changing anything.

## Supported Python versions

A repo can be on any Python version in `PYTHONS` (`src/jetstream/sync.py`), so one whose dependencies aren't ready for a new Python doesn't hold the others back ([dev-environment.md](src/jetstream/docs/core/dev-environment.md#python-version)). jetstream is installed into each repo's `.venv`, so its own `requires-python` is the range of all of them, and `jetstream lint` runs on each. It can't use a feature the oldest doesn't have, which ruff and ty check for.

To add or drop a version:

1. Change `PYTHONS`, `requires-python` in core's part (`src/jetstream/parts/core/pyproject.toml`, the newest version) and jetstream's own `requires-python` in `pyproject.toml` (the range). Tests check that they agree.
1. Update the docs that name the versions.
1. Run `uv lock`, `uv sync` and `jetstream sync`.

Versions are dropped by hand, when we decide to, not on a date. It's a breaking change (`feat!:`), because a repo that still allows the version can't take the release, so move every repo off it first.

## Licenses of the tools jetstream installs

Every tool jetstream installs is a development tool, so it may have any open-source license except that an AGPL one needs a review first ([licensing.md](src/jetstream/docs/core/licensing.md#development-tools)). `tests/test_dev_tool_licenses.py` checks these against a list of the open-source SPDX license IDs (`OPEN_SOURCE`), by ID, so a source-available license such as `FSL-1.1-Apache-2.0` doesn't pass for Apache:

- **every Python package** that a pack's extra installs, with its dependencies, using its installed metadata: its SPDX license expression, or, if it has none, its license classifiers (`OPEN_SOURCE_CLASSIFIERS`);
- **every Node package** in `src/jetstream/node/*/package-lock.json`;
- **every binary** in `binaries.toml`, by its `license`. Bumping one, by hand or in the `binary pins` workflow, fails if the tool's license file changed since the pinned version ([Keeping the binary tools current](#keeping-the-binary-tools-current)). `bin/update-binary.py --check` also fails if GitHub reports a different license for the tool's repo, except for a tool whose org has an IP allow list that refuses the token (trivy's);
- **what's bundled inside a package**, under a license of its own, which no metadata shows. It's recorded by hand in `dev-tool-licenses.toml`'s `[bundled]`, such as the GPL ShellCheck binary in `shellcheck-py`'s wheels.

When you add a tool, check what its wheels contain and record anything bundled. A license that isn't on the list fails until someone reviews it. If it's open source, add it to the list. A missing one, one that isn't an SPDX expression, or an AGPL one goes in `[reviewed]` instead, with a comment saying why it's allowed.

## Releasing

Releases are cut by [release-please](https://github.com/googleapis/release-please), from the Conventional Commits on `main`:

1. Every push to `main` runs the `release-please` workflow. It opens, or updates, a release PR from the `release-please--branches--main--components--cloudfeaster-jetstream` branch. The PR sets the next version in `pyproject.toml` and `uv.lock`, and adds the commits since the last release to `CHANGELOG.md`.
1. Merge the release PR like any other, once `jetstream lint` passes. The workflow then tags the merge commit `vX.Y.Z` and creates the GitHub Release.

The commits decide the version. Before 1.0.0, a breaking change (`feat!:`) or a `feat:` bumps the minor version, and a `fix:` bumps the patch version. From 1.0.0 on, a breaking change bumps the major version. A change is breaking if a repo must change something it owns to take the release.

A dependency update (`build(deps):`) is released too, as a patch version, because jetstream's pins are what other repos get. `release-please-config.json`'s `changelog-sections` lists the commit types that are: those marked `hidden` don't make a release on their own, and aren't in `CHANGELOG.md`.

Two org rulesets protect the tags: only the `cloudfeaster-release` App can create a tag, and no one, the App and org owners included, can move or delete one. So a release's only source is release-please, and a tag can't be created by hand, even by an owner. If a release fails between merging the release PR and tagging, rerun the `release-please` workflow. The rulesets are part of the org's setup, and are checked every night. They replace a `vX.Y.Z` tag name pattern, which GitHub Team doesn't enforce (decision 9 in #1).

### How jetstream is distributed

jetstream is published only as source, at its `vX.Y.Z` tags. jetstream not distributing the tools it installs is what lets it include them whatever their license ([licensing.md](src/jetstream/docs/core/licensing.md)), so it's a rule, not just how things happen to work today:

1. **A jetstream wheel is only ever built on the machine that installs it.** `uv sync` fetches jetstream's source at the pinned tag and builds the wheel there. jetstream's build hook downloads each CLI binary pinned in `binaries.toml` from its publisher's own GitHub releases, checks its SHA-256, and puts it in that wheel.
1. **jetstream wheels are never published.** They aren't on PyPI or any other package index, they're never attached to a GitHub Release, and no container image has jetstream installed. CI doesn't keep them either: the generated `jetstream-lint.yaml` turns off uv's GitHub Actions cache.
1. **A wheel only installs the tools on that machine.** The binaries in it come from their publishers, and the wheel is used only to put them in the repo's `.venv/bin`. jetstream's Python tools, such as `shellcheck-py`, come from PyPI.

Each tool runs as a separate program on a repo's code and isn't linked into it, so even a GPL-3.0 one, such as ShellCheck, doesn't change that code's license.

A release is only its tag and its GitHub Release notes, and the `release-assets` workflow fails if one ever has a file attached. Changing any of this, for example publishing a built wheel, needs a licensing review first.

### Setting up the release App

release-please acts as a GitHub App, `cloudfeaster-release`, rather than with the workflow's `GITHUB_TOKEN`, because GitHub starts no workflows from anything `GITHUB_TOKEN` does. The release PR would then never get the `jetstream lint` check that the org ruleset requires, and could never merge. One App serves every repo that releases.

Do these as an org owner, in the browser:

1. **Create the App** at <https://github.com/organizations/cloudfeaster/settings/apps/new>:
    - GitHub App name: `cloudfeaster-release`
    - Homepage URL: `https://github.com/cloudfeaster/jetstream`. It's required but unused.
    - Webhook: untick **Active**.
    - Repository permissions (leave everything else at **No access**):
        - Contents: **Read and write**, for the release branch and its commit, tags and GitHub Releases
        - Pull requests: **Read and write**, to open and update the release PR
        - Issues: **Read and write**, for the `autorelease: pending` and `autorelease: tagged` labels release-please puts on the PR
        - Metadata: **Read-only** (required)
    - Where can this GitHub App be installed? **Only on this account**.
    - Click **Create GitHub App**.
1. **Copy the client ID and create a private key.** Note the **Client ID** (`Iv23li...`), then click **Private keys → Generate a private key**. That `.pem` file is the App's password.
1. **Install the App:** **Install App → Install** next to `cloudfeaster`, then **Only select repositories → jetstream**. Add more repos here later, as they start releasing.
1. **Create the `release` environment** in the repo: **Settings → Environments → New environment**, named `release`. Under **Deployment branches and tags**, choose **Selected branches and tags** and add `main`. Only runs from `main` can then read the key.
1. **Give the environment the client ID and key:**

    ```bash
    gh variable set RELEASE_APP_CLIENT_ID -R cloudfeaster/jetstream --env release --body 'Iv23li...'
    gh secret set RELEASE_APP_PRIVATE_KEY -R cloudfeaster/jetstream --env release < ~/Downloads/cloudfeaster-release.*.private-key.pem
    ```

    For another repo, repeat steps 4 and 5 with its name. Keep the `.pem` somewhere safe until every repo that needs it has a copy, then delete it. A new key can always be generated on the App's page.

The workflow asks for a token with only the Contents, Issues and Pull requests permissions, so it stays that narrow even if the App is given more.

## Conventions

jetstream follows the conventions it ships, in [`.jetstream/docs/core/`](.jetstream/docs/core/): [GitHub Actions](.jetstream/docs/core/github-actions.md), [Markdown](.jetstream/docs/core/markdown.md), [JSON](.jetstream/docs/core/json.md), [diagrams](.jetstream/docs/core/diagrams.md) and [licensing](.jetstream/docs/core/licensing.md). `jetstream sync` writes those files from `src/jetstream/docs/`, so edit them there.
