#!/usr/bin/env bash
#
# Bump every binary tool in binaries.toml that's behind its latest release
# (bin/update-binary.py --all), and commit the change, on top of the commit
# checked out, to the binary-pins/update branch, then open a pull request for
# it, or update the open one. With nothing to bump, close any open one. If a
# tool can't be bumped, the others still are, and the script then fails.
#
# The commit is made through GitHub's API, so GitHub signs it. gh needs a
# token that can write contents and pull requests, in GH_TOKEN. The API calls
# are the ones in run-update-jetstream.sh, which jetstream ships.

set -euo pipefail

BRANCH="binary-pins/update"
BASE="main"
PINS="binaries.toml"

if [[ $# != 0 ]]; then
    echo "usage: $(basename "$0")" >&2
    exit 1
fi

toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

# Each line is "<tool>: <old version> -> <new version>".
failed=0
bin/update-binary.py --all > "${tmp}/bumps" || failed=1
cat "${tmp}/bumps"

# A file, not a pipe, so set -e stops the script if gh fails.
gh api "repos/{owner}/{repo}/pulls?state=open&head={owner}:${BRANCH}" --jq '.[] | "\(.number)\t\(.title)"' > "${tmp}/pr"
number=""
title=""
if [[ -s "${tmp}/pr" ]]; then
    IFS=$'\t' read -r number title < "${tmp}/pr"
fi

if git diff --quiet HEAD -- "${PINS}"; then
    if [[ "${failed}" != 0 ]]; then
        # The open pull request may be for the tool that failed, so leave it.
        echo "*** binary pins: nothing was bumped, and a tool couldn't be" >&2
        exit 1
    fi
    echo "binary pins: no pin is behind a release that's past the cooldown"
    if [[ -n "${number}" ]]; then
        echo "binary pins: closing #${number}"
        gh api --silent -X POST "repos/{owner}/{repo}/issues/${number}/comments" -f body="Closed by the binary pins workflow: no pin is behind a latest release that's past the cooldown."
        gh api --silent -X PATCH "repos/{owner}/{repo}/pulls/${number}" -f state=closed
    fi
    exit 0
fi

tools=()
while read -r tool old _ new; do
    tools+=("${tool%:} ${new}")
    want="fix: bump ${tool%:} from ${old} to ${new}"
done < "${tmp}/bumps"
if [[ "${#tools[@]}" != 1 ]]; then
    list="$(printf ', %s' "${tools[@]}")"
    want="fix: bump binary tools (${list#, })"
fi

base="$(git rev-parse HEAD)"
base_tree="$(git rev-parse 'HEAD^{tree}')"
parent=""
if [[ "${title}" == "${want}" ]]; then
    parent="$(gh api "repos/{owner}/{repo}/commits/${BRANCH}" --jq '.parents[0].sha')"
fi
if [[ "${parent}" == "${base}" ]]; then
    echo "binary pins: #${number} already makes this change"
    exit "${failed}"
fi

bumps="$(sed 's/^/- /' "${tmp}/bumps")"
# (through a file, since Bash 3.2, which macOS has, can't parse a here-document
# with an odd number of apostrophes inside $(...))
cat > "${tmp}/body" << EOF
Bumps the binary tools pinned in \`${PINS}\` that are behind a release at least 7 days old:

${bumps}

Each SHA-256 is of the asset downloaded from the release, and matches the checksums file the project publishes. Each tool's license file is the same as in the version pinned before.

Opened by the \`binary-pins.yaml\` workflow, which resets \`${BRANCH}\` when there's a newer release or \`${BASE}\` moves on, so don't push to it.
EOF
body="$(cat "${tmp}/body")"

jq -n --arg base "${base_tree}" --arg path "${PINS}" --rawfile content "${PINS}" \
    '{base_tree: $base, tree: [{path: $path, mode: "100644", type: "blob", content: $content}]}' > "${tmp}/tree.json"
tree="$(gh api -X POST "repos/{owner}/{repo}/git/trees" --input "${tmp}/tree.json" --jq .sha)"
commit="$(gh api -X POST "repos/{owner}/{repo}/git/commits" -f message="${want}" -f tree="${tree}" -f "parents[]=${base}" --jq .sha)"
if gh api --silent "repos/{owner}/{repo}/git/ref/heads/${BRANCH}" 2> /dev/null; then
    gh api --silent -X PATCH "repos/{owner}/{repo}/git/refs/heads/${BRANCH}" -f sha="${commit}" -F force=true
else
    gh api --silent -X POST "repos/{owner}/{repo}/git/refs" -f ref="refs/heads/${BRANCH}" -f sha="${commit}"
fi

if [[ -n "${number}" ]]; then
    gh api --silent -X PATCH "repos/{owner}/{repo}/pulls/${number}" -f title="${want}" -f body="${body}"
    echo "binary pins: updated #${number}"
else
    gh api -X POST "repos/{owner}/{repo}/pulls" -f title="${want}" -f head="${BRANCH}" -f base="${BASE}" -f body="${body}" --jq '"binary pins: opened #\(.number)"'
fi
exit "${failed}"
