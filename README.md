# jetstream

<p align="center">
  <img src="assets/jetstream-hero.svg" alt="jetstream logo: a cloud with orange jet streams" width="480">
</p>

jetstream provides the standardized, versioned and enforced engineering capabilities that enable humans and AI agents to consistently build, verify, secure and evolve software across all Cloudfeaster projects. The projects explore Cloudfeaster's [research agenda](https://cloudfeaster.com/research-agenda/), and jetstream is designed to support the following expectations:

- many projects simultaneously active
- few (probably one) humans working on all the projects
- agents write the majority of the code
- AI is embedded in products
- products operate in a hostile environment
- costs are kept low, both upfront and ongoing

> **Status:** stable since v1.0.0. Releases follow [semantic versioning](https://semver.org/), and the [changelog](CHANGELOG.md) lists what each one changes.

## How it works

jetstream is a Python package, `cloudfeaster-jetstream`, that a repo adds as a dev dependency pinned to a release tag. `uv sync` installs it and its tools into the repo's `.venv`, and `jetstream sync` writes the configuration: tool settings, pre-commit hooks, CI workflows, VS Code settings, Claude Code skills and shared docs. Every tool and GitHub Action is pinned, and every binary's hash is checked when it's downloaded. When a new release comes out, a workflow in each repo opens a pull request to take it.

The conventions tell an agent what to do, and the checks, run at each commit and again in CI, catch it when it doesn't. The [behavioral guidelines](src/jetstream/docs/core/behavioral-guidelines.md) say how to work, the [development workflow](src/jetstream/docs/core/dev-workflow.md) says how a change gets to `main`, and the `/jetstream-ship` skill stops for a person's go-ahead before it merges.

## Packs

A repo selects packs in `[tool.jetstream] packs`. Each pack's name links to its docs:

| Pack | For |
|---|---|
| [`core`](src/jetstream/docs/core/) | every repo: YAML, JSON, Markdown, shell, SQL, diagrams, GitHub Actions, secrets, data files, vulnerabilities, tests and CI |
| [`python`](src/jetstream/docs/python/python.md) | Python packages: ruff, ty, bandit, pip-audit, test coverage, a product license check and more |
| [`website`](src/jetstream/docs/website/website.md) | Astro sites on GitHub Pages |
| [`redirect`](src/jetstream/docs/redirect/redirect.md) | a GitHub Pages site that sends another domain to a website's |

## Quick start

You need [uv](https://docs.astral.sh/uv/), and [Node](https://nodejs.org/) for a website. jetstream runs on Linux x86_64, Linux arm64 and macOS arm64.

An org sets itself up for jetstream once, before its first repo uses it: see [org-setup.md](src/jetstream/docs/core/org-setup.md).

**For a new repo**, run this in a clone of it, with the [latest release](https://github.com/cloudfeaster/jetstream/releases/latest) as `vX.Y.Z`:

```bash
uvx --from "git+https://github.com/cloudfeaster/jetstream@vX.Y.Z" jetstream new-repo --description "What the repo is"
source cfg4dev.sh
```

[new-repo.md](src/jetstream/docs/core/new-repo.md) has all the steps, from creating the repo to merging its first pull request.

**For an existing repo**, follow [adopting.md](src/jetstream/docs/core/adopting.md).

## What's next

- **Using jetstream day to day:** the [development environment](src/jetstream/docs/core/dev-environment.md) and the [development workflow](src/jetstream/docs/core/dev-workflow.md)
- **Every convention jetstream ships:** [the core docs](src/jetstream/docs/core/), and each pack's docs, linked above
- **Why jetstream works the way it does:** its [design decisions](CONTRIBUTING.md#design-decisions) and [how it's distributed](CONTRIBUTING.md#how-jetstream-is-distributed)
- **Working on jetstream:** [CONTRIBUTING.md](CONTRIBUTING.md)
- **Reporting a vulnerability:** [SECURITY.md](SECURITY.md)
- **What's changed:** the [changelog](CHANGELOG.md)
