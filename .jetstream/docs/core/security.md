<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# Security

The security model for Cloudfeaster repos: the assets it protects, the threats it addresses, the controls in place, and the risks that have been accepted. Each control is described in full in the document it links to. To report a vulnerability, see the repo's `SECURITY.md`, or the org's if the repo has none.

## Assets

- **The default branch (`main`) of every repo**, which is the source of everything that is run, released or published.
- **jetstream**, because each release installs tools and workflows in every other repo.
- **Credentials**, in particular the private keys of the org's GitHub Apps, which can grant access to more than one repo.
- **Published output**: releases and websites.
- **Confidential data**, such as customer or account data, which must never be committed to a repo.

## Threats

- **A compromised dependency, tool or action**, which runs with the access of the job or developer machine it runs on.
- **An exposed secret**, in a commit, the git history or a published site.
- **Untrusted input**, such as a pull request from a fork, that runs with a repo's credentials.
- **A known vulnerability** in a dependency or tool.
- **An error** by a person or an agent.

## Principles

1. **Least privilege.** Code gets only the access it needs. Removing access is preferred to monitoring its use.
1. **Defense in depth.** Controls are layered, so that no single one is relied on alone. For example, a compromised release has to pass the waiting period, version pinning and the vulnerability scans, and then runs with limited permissions.
1. **Controlled change.** Dependencies, tools and actions are pinned. New versions are adopted through pull requests, after a waiting period.
1. **Automated enforcement.** Rules are enforced by checks wherever possible, not by convention alone.
1. **No bypass.** The rules that protect `main` apply to everyone, including org owners and agents.
1. **Documented exceptions.** Every exception records its reason, and an accepted vulnerability has an expiry date.
1. **Proportionate controls.** A control is added only when its benefit justifies its maintenance cost and any third party it requires trusting.

## Controls

jetstream installs the same controls in every repo, at the same versions, and `jetstream check` fails if a repo's copy of a file jetstream owns has been altered. The checks run at every commit and again in CI, and a pull request that fails one can't merge.

### Changes to `main`

| Control | Purpose |
|---|---|
| Pull request required, with no direct or force push and no deletion | every change is visible, attributable and checked before it takes effect |
| Signed commits required | a commit's author can be verified |
| `jetstream lint` required, on a branch that's up to date with `main` | no change merges without passing every check |
| No bypass, including for org owners | a compromised or careless owner account is held to the same rules |

Details: [dev-workflow.md](dev-workflow.md#the-rules), [org-setup.md](org-setup.md#8-protect-every-default-branch).

### Software supply chain

| Control | Purpose |
|---|---|
| Lockfiles for Python and npm packages, checked at every commit | installs use exactly the locked versions, which change only through a pull request |
| Exact version pins for every tool jetstream installs | a tool changes only in a jetstream release |
| SHA-256 verification of downloaded binaries | an altered download is rejected |
| A 7-day waiting period for new versions, except security updates | most compromised releases are withdrawn before they can be adopted |
| Updates delivered as pull requests, with each major version separate | every upgrade is checked, and can be reviewed on its own |
| jetstream releases adopted whole, through a pull request | tools and their configuration are tested together, and can't drift apart |
| Release tags that only the release App can create, and no one can move or delete (jetstream) | a published release can't be replaced |

Details: [dev-workflow.md](dev-workflow.md#dependency-updates), [jetstream-update.md](jetstream-update.md), and [Releasing](https://github.com/cloudfeaster/jetstream/blob/main/CONTRIBUTING.md#releasing) in jetstream's `CONTRIBUTING.md`.

### GitHub Actions

| Control | Purpose |
|---|---|
| An org-wide allowlist of actions | a third-party action runs only if it was approved |
| Every action pinned to a full commit SHA, enforced by the org | a moved tag can't introduce different code |
| `permissions: {}` by default, with each job granted only what it needs | a compromised job has little access to misuse |
| Checkouts that don't keep the job's credentials | later steps can't read them from the repo's git configuration |
| An org-wide allowlist of workflow events | events such as `pull_request_target`, which can give untrusted input a repo's credentials, can't start a workflow |
| Approval required for workflows from external contributors' forks | an outsider's code doesn't run in CI unreviewed |
| GitHub-hosted runners only, with repos unable to add their own | each job starts on a clean machine and leaves nothing behind |
| Separate GitHub Apps for separate tasks, each with minimal permissions | one stolen key doesn't grant every kind of access |
| App keys stored in environments restricted to `main` | a workflow modified on another branch can't read a key |
| Harden-Runner in every job, in public repos that turn it on | the hosts each job contacts are recorded, so an unexpected one can be found |
| `zizmor`, at its strictest setting | insecure workflows are found before they merge |

Details: [github-actions.md](github-actions.md), [org-setup.md](org-setup.md#3-restrict-github-actions).

### Secrets and confidential data

| Control | Purpose |
|---|---|
| `gitleaks`, on the full git history and staged changes | a secret is stopped before it's committed, and a committed one is found, even if it was later deleted |
| GitHub secret scanning and push protection, on public repos | a recognized secret is blocked before it reaches GitHub |
| `forbid-file-types`, on the full git history | spreadsheets, databases, PDFs and other data files can't be committed |
| A documented procedure for rewriting history | confidential data that reaches `main` can be removed |

Details: [dev-environment.md](dev-environment.md#data-files), [org-setup.md](org-setup.md#5-turn-on-code-security-for-every-repo), [rewriting-history.md](rewriting-history.md).

### Vulnerabilities and insecure code

| Control | Purpose |
|---|---|
| `trivy`, at every commit and every night | a known vulnerability is found, including one disclosed after the code merged |
| `pip-audit`, at every commit and every night (python pack) | a second source of advisories for Python packages |
| Dependabot alerts and security updates | a fix is proposed as soon as one is available |
| Exceptions that expire after 7 days | an accepted vulnerability is reviewed again rather than forgotten |
| A nightly check for exceptions that are no longer needed | exceptions don't outlive their reason |
| `bandit` and ruff's security rules (python pack) | insecure Python code is found before it merges |
| CodeQL, on public repos | insecure code is found by deeper analysis |
| Private vulnerability reporting, on public repos | a researcher can report a problem without disclosing it |

Details: [dev-environment.md](dev-environment.md#vulnerabilities), [python.md](https://github.com/cloudfeaster/jetstream/blob/main/src/jetstream/docs/python/python.md), [org-setup.md](org-setup.md#5-turn-on-code-security-for-every-repo).

### Published websites

These apply to repos with the website pack, except domain verification and HTTPS, which also apply to the redirect pack.

| Control | Purpose |
|---|---|
| A scan of the built site before every deployment | secrets, source maps, hidden files and image metadata, such as GPS locations, aren't published |
| Deployment only from `main` | only content that passed the checks and was merged is published |
| Custom domains verified for the org | another account can't publish a site on the domain |
| HTTPS enforced | visitors' traffic can't be read or altered |

Details: [website.md](https://github.com/cloudfeaster/jetstream/blob/main/src/jetstream/docs/website/website.md).

### Organization

| Control | Purpose |
|---|---|
| Two-factor authentication required | a stolen password isn't enough to gain access |
| No access to repos by default, and only owners can create them | a compromised member account has limited reach |
| Code security settings enforced on every repo | a repo can't turn them off |
| Wikis, projects and discussions turned off | outsiders can't publish content under the org's name |

Details: [org-setup.md](org-setup.md).

## Accepted risks

Each entry states the risk, the rationale for accepting it, and the conditions that require it to be reassessed. Accepted vulnerabilities in dependencies are recorded separately, as dated exceptions ([dev-environment.md](dev-environment.md#vulnerabilities)).

### App keys are exposed to third-party tools in CI

**Risk.** Workflows that run as a GitHub App, such as `jetstream-update.yaml` and the `jetstream-prune-*.yaml` workflows, install and run jetstream's tools in the same job that holds the App's key. A compromised tool could obtain the key. The key of the jetstream update App gives write access to every repo where that App is installed.

**Rationale.** A compromised version would first have to pass version pinning and the 7-day waiting period. The mitigation is to divide each workflow into one job that runs the tools and another that holds the key. This roughly doubles the length of each workflow, and has little effect until every workflow that uses the key is divided.

**Reassess if:**

- an App is granted additional permissions, or is installed on a more sensitive repo;
- a single shared workflow could hold the key and open pull requests for the others, which would reduce the cost of the mitigation;
- a compromised version is adopted despite the waiting period.

If a key may have been exposed, replace it as described in [jetstream-update.md](jetstream-update.md#adding-a-repo) or [dependabot-alerts.md](dependabot-alerts.md#adding-a-repo).

### CI jobs' network connections aren't restricted

**Risk.** A compromised tool or action in a CI job could send data to an external host. In a public repo that turns on [Harden-Runner](https://github.com/step-security/harden-runner), the connection is recorded, but it's stopped only if the host is one StepSecurity lists as malicious or Harden-Runner detects an attack. Otherwise it's found only if someone reads the results. In a private repo, it isn't recorded either.

**Rationale.** Harden-Runner's free tier doesn't cover private repos, and most of the jobs hold no secrets. In public repos, restricting connections needs a list of the hosts each job uses, which the recorded results will provide; that step is planned ([#46](https://github.com/cloudfeaster/jetstream/issues/46)). It will reduce the risk rather than remove it, because the hosts a job must be allowed to reach include `github.com`, itself a possible destination for stolen data.

**Reassess if:**

- the recorded results show which hosts each job needs;
- a private repo begins to publish packages or deploy to a cloud provider;
- a job requires a credential that can't be isolated from the tools it runs.

## What's next

- [org-setup.md](org-setup.md): the org settings that support these controls
- [github-actions.md](github-actions.md): the rules for writing workflows
- [dev-environment.md](dev-environment.md#vulnerabilities): how to handle a vulnerability
