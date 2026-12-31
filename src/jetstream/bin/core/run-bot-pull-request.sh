#!/usr/bin/env bash
#
# Open, update or close the one pull request that a nightly workflow keeps, for
# the scripts that work out a change (the run-prune-*.sh ones, and jetstream's
# own bin/update-*.sh). BRANCH belongs to the workflow, which resets it. Run it
# from the repo's root.
#
#     run-bot-pull-request.sh open NAME BRANCH TITLE BODY_FILE PATH...
#     run-bot-pull-request.sh close NAME BRANCH COMMENT
#
# open commits each PATH as it is in the working tree, on top of the commit
# checked out, to BRANCH, then opens a pull request for it, or updates the open
# one; it does nothing if the open one already makes this change. close
# comments on the open one and closes it, if there is one. NAME starts each
# line of output.
#
# The commit is made through GitHub's API, so GitHub signs it. gh needs a
# token that can write contents and pull requests, in GH_TOKEN. The API calls
# are the ones in run-update-jetstream.sh, which doesn't use this script: its
# uv sync can replace this one with a newer release's while it runs.

set -euo pipefail

BASE="main"

if [[ ! ("${1:-}" == open && $# -ge 6) && ! ("${1:-}" == close && $# == 4) ]]; then
    echo "usage: $(basename "$0") open NAME BRANCH TITLE BODY_FILE PATH... | close NAME BRANCH COMMENT" >&2
    exit 1
fi
# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
action="$1"
name="$2"
branch="$3"
shift 3

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

# A file, not a pipe, so set -e stops the script if gh fails.
gh api "repos/{owner}/{repo}/pulls?state=open&head={owner}:${branch}" --jq '.[] | "\(.number)\t\(.title)"' > "${tmp}/pr"
number=""
title=""
if [[ -s "${tmp}/pr" ]]; then
    IFS=$'\t' read -r number title < "${tmp}/pr"
fi

if [[ "${action}" == close ]]; then
    if [[ -n "${number}" ]]; then
        echo "${name}: closing #${number}"
        gh api --silent -X POST "repos/{owner}/{repo}/issues/${number}/comments" -f body="$1"
        gh api --silent -X PATCH "repos/{owner}/{repo}/pulls/${number}" -f state=closed
    fi
    exit 0
fi

want="$1"
body="$(cat "$2")"
shift 2

base="$(git rev-parse HEAD)"
base_tree="$(git rev-parse 'HEAD^{tree}')"
# The tree the commit will have, worked out in an index of its own. The title
# doesn't always say everything the change does, so it's compared too.
export GIT_INDEX_FILE="${tmp}/index"
git read-tree HEAD
git add --force -- "$@"
want_tree="$(git write-tree)"
unset GIT_INDEX_FILE
current=""
if [[ "${title}" == "${want}" ]]; then
    current="$(gh api "repos/{owner}/{repo}/commits/${branch}" --jq '"\(.parents[0].sha) \(.commit.tree.sha)"')"
fi
if [[ "${current}" == "${base} ${want_tree}" ]]; then
    echo "${name}: #${number} already makes this change"
    exit 0
fi

for path in "$@"; do
    jq -n --arg path "${path}" --rawfile content "${path}" '{path: $path, mode: "100644", type: "blob", content: $content}'
done > "${tmp}/files"
jq -s --arg base "${base_tree}" '{base_tree: $base, tree: .}' "${tmp}/files" > "${tmp}/tree.json"
tree="$(gh api -X POST "repos/{owner}/{repo}/git/trees" --input "${tmp}/tree.json" --jq .sha)"
commit="$(gh api -X POST "repos/{owner}/{repo}/git/commits" -f message="${want}" -f tree="${tree}" -f "parents[]=${base}" --jq .sha)"
if gh api --silent "repos/{owner}/{repo}/git/ref/heads/${branch}" 2> /dev/null; then
    gh api --silent -X PATCH "repos/{owner}/{repo}/git/refs/heads/${branch}" -f sha="${commit}" -F force=true
else
    gh api --silent -X POST "repos/{owner}/{repo}/git/refs" -f ref="refs/heads/${branch}" -f sha="${commit}"
fi

if [[ -n "${number}" ]]; then
    gh api --silent -X PATCH "repos/{owner}/{repo}/pulls/${number}" -f title="${want}" -f body="${body}"
    echo "${name}: updated #${number}"
else
    number="$(gh api -X POST "repos/{owner}/{repo}/pulls" -f title="${want}" -f head="${branch}" -f base="${BASE}" -f body="${body}" --jq .number)"
    echo "${name}: opened #${number}"
fi
