<!-- Written by `jetstream sync` from cloudfeaster/jetstream's docs; don't edit. -->

# Rewriting the git history

How to take a file out of every commit on `main`, when the `forbid-file-types` hook finds one with real data in it ([dev-environment.md](dev-environment.md#data-files-in-the-history)). An org owner does it, since the org's rulesets block it for everyone. If the file is harmless, add an exception instead. If its commits are only on your branch, fix the branch instead.

It's a last resort: it disrupts everyone who uses the repo, and it can't be fully undone once people have cloned the result. Read the implications before deciding.

## What it doesn't do

**It doesn't make the data private again.** Every clone and fork made before the rewrite still has the file, and neither you nor GitHub can take it back. So first treat the data as exposed:

- **Change any credential in it**, such as a password, key or token. Once an old secret no longer works, a rewrite usually isn't needed.
- **If it's about a person, a customer or an account**, find out who has to be told, and when, before you start. The history you're about to remove is the evidence of who could have seen what, and since when.

## What it breaks

- **Every commit from the first one with the file onwards gets a new SHA.** So does every signed commit before it, and what follows, because removing a signature changes the commit.
- **Commits and tags lose their signatures**, so GitHub no longer shows them as verified. Don't sign them again: your signature would vouch for commits other people made. The rulesets check what's pushed once they're back on, not the commits already there.
- **Every clone has to be replaced.** One `git pull` and `git push` from an old clone brings the file back.
- **Open pull requests** have to be merged or closed first. Merging one that's based on the old history brings the file back too.
- **Old pull requests** lose their diffs, or show them wrongly. GitHub also keeps their old commits, with the file, until GitHub Support removes them.
- **Release tags move to new commits.** If they can't, because a ruleset protects them, they keep the file reachable. A repo that depends on this one by tag has the old SHA in its lockfile, and has to lock it again.
- **Anything else that names an old SHA stops matching**: `history` exceptions, `.gitleaksignore` entries, links in issues, docs and `CHANGELOG.md`, and workflows pinned to one of the repo's commits.

## 1. Prepare

1. **Agree a time** with everyone who pushes to the repo. Nobody pushes from now until the last step.
1. **Remove the file from `main`** in a pull request, if it's still there, along with whatever needs it. The rewrite removes it from the latest commit too.
1. **Merge or close every open pull request**, Dependabot's, jetstream's and release-please's included, and delete the branches you don't need.
1. **List the paths to remove.** The hook names each one. If the file was ever renamed, include every path it had, even one whose type isn't forbidden.

## 2. Rewrite a fresh clone

Nothing here changes GitHub, so you can throw the clone away and start again. You need [git-filter-repo](https://github.com/newren/git-filter-repo) 2.47 or later, which `uvx` runs without installing it.

1. **Make a backup**, in an empty folder outside any repo. It's the only way back, and it still has the data, so keep it somewhere private:

    ```bash
    git clone --mirror git@github.com:<org>/<repo>.git backup.git
    ```

1. **Rewrite a second clone**, with a `--path` for each path:

    ```bash
    git clone git@github.com:<org>/<repo>.git rewrite
    cd rewrite
    uvx git-filter-repo --sensitive-data-removal --invert-paths --path <path> --path <path>
    ```

1. **Check that the files are gone** from every branch and tag. This prints nothing:

    ```bash
    git log --all --oneline -- <path> <path>
    ```

    Then run the hook's script here, from the `.venv` of the clone you normally work in: `<your clone>/.venv/bin/run-forbid-file-types.sh`. It checks the current branch, and any `history` exceptions show up as findings, because their SHAs have changed (step 5).

1. **Note what GitHub Support will ask for**: the first changed commit (the first SHA on each line), and how many pull requests are affected:

    ```bash
    cat .git/filter-repo/first-changed-commits
    grep -c '^refs/pull/.*/head$' .git/filter-repo/changed-refs
    ```

    Keep `.git/filter-repo/commit-map` too. It lists each old SHA with its new one.

## 3. Lift the rules for this repo

Two rulesets ([org-setup.md](org-setup.md#8-protect-every-default-branch)) block the push. Lift them for this repo only, never by disabling a ruleset, which would unprotect every repo in the org. The commands need the `admin:org` scope, as org-setup.md says.

1. **Leave the repo out of `default branch`**, after saving the ruleset so you can put it back:

    ```bash
    ID=$(gh api orgs/<org>/rulesets --jq '.[] | select(.name == "default branch") | .id')
    gh api "orgs/<org>/rulesets/$ID" | jq '{name, target, enforcement, bypass_actors, conditions, rules}' > ruleset.json
    jq '.conditions.repository_name.exclude += ["<repo>"]' ruleset.json | gh api -X PUT "orgs/<org>/rulesets/$ID" --input -
    ```

1. **Set the repo's `jetstream` custom property to `false`**, which takes it out of `default branch: jetstream lint`:

    ```bash
    gh api -X PATCH orgs/<org>/properties/values --input - <<< '{"repository_names": ["<repo>"], "properties": [{"property_name": "jetstream", "value": "false"}]}'
    ```

1. **If the org has rulesets that protect tags**, and the repo has tags, leave the repo out of those as well, the same way, each with a saved file of its own.

## 4. Push, and put the rules back

1. **Push every branch and tag**, from the `rewrite` clone:

    ```bash
    git push --force --mirror origin
    ```

    It always ends in an error, because GitHub doesn't let anyone change `refs/pull/...`. If any other ref is rejected, a rule still covers it: lift that rule, and push again.

1. **Put the rules back straight away**, whether or not the push worked. Do the same for any tag ruleset:

    ```bash
    gh api -X PUT "orgs/<org>/rulesets/$ID" --input ruleset.json
    gh api -X PATCH orgs/<org>/properties/values --input - <<< '{"repository_names": ["<repo>"], "properties": [{"property_name": "jetstream", "value": "true"}]}'
    ```

1. **Check that they're back.** This lists `deletion`, `non_fast_forward`, `required_signatures`, `pull_request` and `required_status_checks`:

    ```bash
    gh api repos/<org>/<repo>/rules/branches/main --jq '.[].type'
    ```

If the result is wrong, `git push --force --mirror` from `backup.git` puts the old history back, while the rules are still lifted.

## 5. Clean up

1. **Ask [GitHub Support](https://support.github.com/) to remove the old commits**, which anyone with a SHA, or an old pull request, can still open. Give them the repo's name, the first changed commits, the number of affected pull requests, and the kind of data, but not the data itself. They only do this for sensitive data whose risk can't be removed another way, such as by changing a password.
1. **Delete other copies on GitHub**: workflow artifacts, caches and logs, release files, and pull request or issue comments that have the data.
1. **Have everyone delete their clones and clone again.** Work that was never pushed is moved across as a patch (`git format-patch`), never by merging or pushing an old branch. Ask the owner of each fork to delete it.
1. **Fix the old SHAs**, in one pull request, using `commit-map`: `history` exceptions, `.gitleaksignore`, and pinned commits. In repos that depend on this one, lock it again.
1. **Delete `backup.git` and `rewrite`** once everything works, since the backup still has the data.

GitHub's own guide has more: [Removing sensitive data from a repository](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/removing-sensitive-data-from-a-repository).
