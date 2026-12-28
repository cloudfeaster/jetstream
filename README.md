# jetstream

<p align="center">
  <img src="assets/jetstream-hero.svg" alt="jetstream logo: a cloud with orange jet streams" width="480">
</p>

<p align="center">
  <a href="https://github.com/cloudfeaster/jetstream/releases/latest"><img src="https://img.shields.io/github/v/release/cloudfeaster/jetstream" alt="latest release"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT"></a>
  <a href="https://github.com/cloudfeaster/jetstream/actions/workflows/jetstream-lint.yaml"><img src="https://github.com/cloudfeaster/jetstream/actions/workflows/jetstream-lint.yaml/badge.svg?branch=main" alt="jetstream lint"></a>
  <a href="https://github.com/cloudfeaster/jetstream/actions/workflows/github-code-scanning/codeql"><img src="https://github.com/cloudfeaster/jetstream/actions/workflows/github-code-scanning/codeql/badge.svg?branch=main" alt="CodeQL"></a>
  <a href="https://github.com/cloudfeaster/jetstream/actions/workflows/jetstream-nightly-sca.yaml"><img src="https://github.com/cloudfeaster/jetstream/actions/workflows/jetstream-nightly-sca.yaml/badge.svg?branch=main" alt="jetstream nightly SCA"></a>
  <br>
  <img src="https://img.shields.io/badge/Maintained%3F-yes-green.svg" alt="Maintained">
  <img src="https://img.shields.io/badge/python-3.13%20%7C%203.14%20%7C%203.15-blue.svg" alt="Python 3.13, 3.14 and 3.15">
  <img src="https://img.shields.io/badge/pyscn-A-brightgreen.svg" alt="pyscn: A">
  <br>
  <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/uv/main/assets/badge/v0.json" alt="uv">
  <img src="https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json" alt="Ruff">
  <img src="https://custom-icon-badges.demolab.com/badge/ty-261230.svg?logo=ty-astral-logo" alt="ty">
  <img src="https://img.shields.io/badge/yamllint-%E2%9C%93-blue.svg" alt="yamllint">
  <img src="https://img.shields.io/badge/mado-%E2%9C%93-blue.svg" alt="mado">
  <img src="https://img.shields.io/badge/shellcheck-%E2%9C%93-blue.svg" alt="shellcheck">
  <img src="https://img.shields.io/badge/pytest-0A9EDC.svg?logo=pytest&logoColor=white" alt="pytest">
  <br>
  <img src="https://img.shields.io/badge/dependabot-%E2%9C%93-025E8C.svg?logo=dependabot" alt="dependabot">
  <img src="https://img.shields.io/badge/SAST-bandit-yellow.svg?logo=python" alt="SAST: bandit">
  <img src="https://img.shields.io/badge/SAST-zizmor-yellow.svg" alt="SAST: zizmor">
  <img src="https://img.shields.io/badge/secrets-gitleaks-red.svg" alt="secrets: gitleaks">
  <img src="https://img.shields.io/badge/SCA-trivy-1904DA.svg" alt="SCA: trivy">
  <img src="https://img.shields.io/badge/SCA-pip--audit-informational.svg" alt="SCA: pip-audit">
</p>

jetstream provides the standardized, versioned and enforced engineering capabilities that enable humans and AI agents to consistently build, verify, secure and evolve software across all Cloudfeaster projects. The projects explore Cloudfeaster's [research agenda](https://cloudfeaster.com/research-agenda/), and jetstream is designed to support the following expectations:

- many projects simultaneously active
- few (probably one) humans working on all the projects
- agents write the majority of the code
- AI is embedded in products
- products operate in a hostile environment
- costs are kept low, both upfront and ongoing

> **Status:** stable since v1.0.0. Releases follow [semantic versioning](https://semver.org/), and the [changelog](CHANGELOG.md) lists what each one changes.

## What you get

All of this comes from one pinned dependency. A repo picks the [packs](#packs) it needs, and between them they provide:

| | |
|---|---|
| **One-command setup** | `source cfg4dev.sh` installs every tool, at the same version on every machine and in CI |
| **20+ checks on every commit** | linting, formatting, types, tests, coverage, dead code, complexity and dependencies, all run again in CI |
| **Security, built in** | scans for secrets (history included), vulnerable dependencies, insecure code and unsafe workflows, with new vulnerabilities caught nightly |
| **Supply chain protection** | tools and actions pinned, downloads verified, and new releases held back for 7 days |
| **License compliance** | every product dependency's license checked against an approved list |
| **Updates that arrive as pull requests** | for dependencies, GitHub Actions and jetstream itself |
| **Exceptions that expire** | an accepted vulnerability gets an end date, so it's reviewed again rather than forgotten |
| **Agents that know the rules** | Claude Code skills to start a repo, start a feature, ship it and patch a vulnerability |
| **Websites, end to end** | build, link, performance and accessibility checks, then deployment to GitHub Pages |

## How it works

jetstream is a Python package, `cloudfeaster-jetstream`, that a repo adds as a dev dependency pinned to a release tag. `uv sync` installs it and its tools into the repo's `.venv`, and `jetstream sync` writes the files that configure them. When a new release comes out, a workflow in each repo opens a pull request to take it.

The conventions tell an agent what to do, and the checks, run at each commit and again in CI, catch it when it doesn't. The [behavioral guidelines](src/jetstream/docs/core/behavioral-guidelines.md) say how to work, the [development workflow](src/jetstream/docs/core/dev-workflow.md) says how a change gets to `main`, and the `/jetstream-ship` skill stops for a person's go-ahead before it merges.

jetstream's agent support is built for [Claude Code](https://code.claude.com/docs): `CLAUDE.md` loads the conventions, and skills such as `/jetstream-new-feature` and `/jetstream-ship` carry out the workflow. The checks are the same whoever, or whatever, writes the code.

## Quick start

You need [uv](https://docs.astral.sh/uv/). jetstream runs on Linux x86_64, Linux arm64 and macOS arm64.

The quickest way is to ask [Claude Code](https://code.claude.com/docs):

- **For a new repo**, run `/jetstream-new-repo` in a clone of jetstream. It asks what you want, creates the repo, sets it up, and opens its first pull request.
- **For an existing repo**, start Claude Code in it and say:

    ```text
    Adopt jetstream in this repo, following https://github.com/cloudfeaster/jetstream/blob/main/src/jetstream/docs/core/adopting.md
    ```

To do it by hand, follow [new-repo.md](src/jetstream/docs/core/new-repo.md) or [adopting.md](src/jetstream/docs/core/adopting.md).

jetstream works in a repo as soon as it's adopted. To harden your GitHub org, require jetstream's checks before anything merges, and get its releases automatically, see [org-setup.md](src/jetstream/docs/core/org-setup.md).

## Packs

A repo selects packs in `[tool.jetstream] packs`. Each pack's name links to its docs:

| Pack | For |
|---|---|
| [`core`](src/jetstream/docs/core/) | every repo: YAML, JSON, Markdown, shell, SQL, diagrams, GitHub Actions, secrets, data files, vulnerabilities, tests and CI |
| [`python`](src/jetstream/docs/python/python.md) | Python packages: ruff, ty, bandit, pip-audit, test coverage, a product license check and more |
| [`website`](src/jetstream/docs/website/website.md) | Astro sites on GitHub Pages |
| [`redirect`](src/jetstream/docs/redirect/redirect.md) | a GitHub Pages site that sends another domain to a website's |

## What's next

- **Using jetstream day to day:** the [development environment](src/jetstream/docs/core/dev-environment.md) and the [development workflow](src/jetstream/docs/core/dev-workflow.md)
- **Every convention jetstream ships:** [the core docs](src/jetstream/docs/core/), and each pack's docs, linked above
- **Why jetstream works the way it does:** its [design decisions](CONTRIBUTING.md#design-decisions) and [how it's distributed](CONTRIBUTING.md#how-jetstream-is-distributed)
- **Working on jetstream:** [CONTRIBUTING.md](CONTRIBUTING.md)
- **Reporting a vulnerability:** [SECURITY.md](SECURITY.md)
- **What's changed:** the [changelog](CHANGELOG.md)
