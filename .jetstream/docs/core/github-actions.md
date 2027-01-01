<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# GitHub Actions

Rules for every workflow, the repo's own and jetstream's. The `zizmor` hook audits them all with zizmor's auditor persona, which reports every finding however unlikely.

## Triggers

Every workflow has a `workflow_dispatch:` trigger, next to its other triggers, so it can be run by hand from the Actions tab (or `gh workflow run`).

## Scheduled workflows

A scheduled workflow that finds something to change, and can work out exactly what the change is, opens a pull request with it. It fails only when a person has to decide something, such as what to do about a new vulnerability, or when it couldn't do its check. A failure that names the change to make leaves someone to make it by hand, and it's easy to miss.

A workflow that opens a pull request, as `jetstream-update.yaml` and the `jetstream-prune-*.yaml` ones do:

- **keeps one pull request**, on a branch only it writes to. It resets the branch when the change or `main` moves on, and closes the pull request once there's nothing to change;
- **runs as a GitHub App**, not with `GITHUB_TOKEN`, whose pushes start no workflows, so `jetstream lint` would never run on the pull request;
- **commits through GitHub's API**, not with `git push`, so GitHub signs the commit;
- **says in the pull request** what `jetstream lint` can't check, if a person has to check it before merging.

`run-bot-pull-request.sh` does the branch, the commit and the pull request, given the files that changed.

In an org that hasn't set the App up ([jetstream-update.md](jetstream-update.md)), a workflow whose check is still worth having fails instead, naming the change, as the `jetstream-prune-*.yaml` ones do. One that isn't is skipped.

## Timeouts

Every job sets `timeout-minutes`, so a hung job fails in minutes rather than GitHub's default of 360. Use 5 for `jetstream lint`'s checks and for a Lighthouse job, which run longer, and 2 for every other job. GitHub has no workflow-wide setting, so put it on each job:

```yaml
jobs:
  lint:
    runs-on: ubuntu-latest
    timeout-minutes: 5
```

## Pin actions to a commit SHA

Pin every action to its full 40-character commit SHA, with the version in a comment:

```yaml
uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1
```

A tag can be moved to different code by the action's owner, or by anyone who compromises them, and every workflow using the tag then runs that code. This has happened: `aquasecurity/trivy-action` had 76 of its 77 version tags repointed at a credential-stealing payload. A SHA can't be moved.

Dependabot still updates SHA-pinned actions, changing the SHA and the comment together. It does that for the repo's own workflows only: the actions in `jetstream-*.yaml` are updated by jetstream's releases. A repo with no workflow of its own has no `github-actions` entry in `.github/dependabot.yml`, so adding its first one needs a `jetstream sync` (`jetstream check` says so). Don't pin to a major tag such as `@v7`: Dependabot never proposes a new major version for one. The org also requires SHA pinning, so a workflow using a tag fails to start.

## Which actions

The org only runs actions written by GitHub, actions in Cloudfeaster's own repos, and an allowlist of third-party actions. Using a new third-party action means adding it to the org allowlist first, or the workflow fails.

## Monitoring network connections

In a public repo, every job starts with [Harden-Runner](https://github.com/step-security/harden-runner), which records the network connections the job makes, so a compromised tool or action that sends data somewhere unexpected leaves a trace. It's off by default. A public repo turns it on in `pyproject.toml`, then runs `jetstream sync`:

```toml
[tool.jetstream]
harden-runner = true
```

`jetstream sync` then puts it first in every job of the `jetstream-*.yaml` workflows. In the repo's own workflows, add it by hand, as each job's first step, before any step that gets a token:

```yaml
- name: Monitor the job's network connections
  uses: step-security/harden-runner@2729a7c62761011636927c1fdd6ae297c79cf96c  # v2.24.1
  with:
    egress-policy: audit
```

- **Only in a public repo.** Its free tier doesn't cover private ones, where it would send the repo's name and each run's ID to its publisher, StepSecurity, and monitor nothing. An `if:` on the step doesn't prevent that: Harden-Runner starts in a `pre:` hook, which GitHub runs whatever the step's condition is. `jetstream check` can't tell whether a repo is public, so when a repo's visibility changes, change the setting too, and its own workflows.
- **The org has to allow `step-security/harden-runner@*` first**, if it restricts which actions can run ([org-setup.md](org-setup.md#3-restrict-github-actions)). Otherwise none of the repo's workflows start, `jetstream lint` included.
- **Always set `egress-policy`**, because its default is `block`. `audit` records connections and lets them through, with two exceptions: it blocks domains and IP addresses that StepSecurity lists as malicious, and it can lock a job down when it detects a high-risk event, such as a process reading the runner's memory ([v2.19.0's release notes](https://github.com/step-security/harden-runner/releases/tag/v2.19.0)). So it can stop a job.
- **The results are public.** Each run's log links to its page on StepSecurity's site, which lists the hosts each job contacted. Nobody is alerted, so someone has to look.

## Permissions and credentials

- Set `permissions: {}` at the top of the workflow, and give each job only the permissions it needs.
- Check out with `persist-credentials: false`, unless a later step has to push.
- Don't put `${{ ... }}` expressions in a `run:` script. Pass them in through `env:` and use the variable, so a value can't inject shell code.
- Give each job a `name:`. A required status check is a job's name, so it must stay the same across changes.
- A secret only `main` should read, such as an app's private key, goes in a GitHub environment that only `main` can deploy to, and the job names the environment (`environment:`).
