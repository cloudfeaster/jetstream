<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# Adopting jetstream

How to bring an existing repo onto jetstream. A new repo starts on it ([new-repo.md](new-repo.md)).

In Claude Code, start in the repo and say:

```text
Adopt jetstream in this repo, following https://github.com/cloudfeaster/jetstream/blob/main/src/jetstream/docs/core/adopting.md
```

The last three steps are only for an org that's set up for jetstream ([org-setup.md](org-setup.md)), which is optional. An org owner does them, or gives the go-ahead for them.

1. **Branch** from `main` ([dev-workflow.md](dev-workflow.md)).

1. **Set up `pyproject.toml`.** A repo that isn't a Python package still gets one, because uv builds its dev environment. The minimum, for the core pack:

    ```toml
    [project]
    name = "<repo name>"
    version = "0.0.0"
    description = "<what the repo is>"
    requires-python = "==3.15.*"  # or another version jetstream supports
    dependencies = []

    [dependency-groups]
    dev = [
        "cloudfeaster-jetstream[core]",
    ]

    [tool.uv]
    package = false  # not a Python package: uv only manages the dev environment

    [tool.uv.sources]
    cloudfeaster-jetstream = { git = "https://github.com/cloudfeaster/jetstream", tag = "<vX.Y.Z>" }

    [tool.jetstream]
    packs = ["core"]
    ```

    `<vX.Y.Z>` is jetstream's [latest release](https://github.com/cloudfeaster/jetstream/releases/latest). The extras on `cloudfeaster-jetstream` are the repo's packs (`[core,python]`, ...), and `[tool.jetstream] packs` lists the same ones. A public repo also sets `harden-runner = true` there, once the org allows the action ([github-actions.md](github-actions.md#monitoring-network-connections)).

1. **Install and sync:**

    ```bash
    uv sync
    uv run jetstream sync
    source cfg4dev.sh
    ```

    `jetstream sync` writes the files jetstream owns, its block in `.gitignore` and its keys in `pyproject.toml` ([dev-environment.md](dev-environment.md)). Where the repo already had one of those files, the repo's version is replaced, so look at `git diff` for anything worth keeping: a setting moves into `pyproject.toml` or the repo's own setup in `cfg4dev.local.sh`, and a check becomes a test.

1. **Remove what jetstream replaces**: the repo's old lint workflows and configs, and its old setup script.

1. **Make the hooks pass:**

    ```bash
    pre-commit run --all-files
    ```

    Fix what they find. Each finding is a real one, but a genuine false positive goes in `.gitleaksignore` or `.trivyignore`. The `forbid-file-types` hook also finds data files deleted long ago, which are still in the history: see [dev-environment.md](dev-environment.md#data-files-in-the-history).

1. **Point the docs at jetstream's.** `CONTRIBUTING.md` links to `.jetstream/docs/`, and `CLAUDE.md` imports the docs Claude should follow:

    ```text
    @.jetstream/docs/core/behavioral-guidelines.md
    @.jetstream/docs/core/dev-workflow.md
    ```

1. **Commit, open a pull request, and merge** once `jetstream lint` passes.

1. **Mark the repo as using jetstream.** An org owner sets the repo's `jetstream` custom property to `true`, in the org's **Settings → Repository → Custom properties → Set values**, or:

    ```bash
    gh api -X PATCH orgs/<org>/properties/values --input - <<< '{"repository_names": ["<repo>"], "properties": [{"property_name": "jetstream", "value": "true"}]}'
    ```

    From then on the org's `default branch: jetstream lint` ruleset requires `jetstream lint` on the repo's default branch ([org-setup.md](org-setup.md)). Mark it only once jetstream is merged: until the workflow is on the default branch, a required check that never runs would block every pull request, the one that adopts jetstream included.

1. **Set up the Dependabot alert sync** for the repo: [dependabot-alerts.md](dependabot-alerts.md), "Adding a repo".

1. **Set up jetstream updates** for the repo: [jetstream-update.md](jetstream-update.md), "Adding a repo".
