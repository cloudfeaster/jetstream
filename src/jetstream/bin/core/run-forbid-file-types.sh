#!/usr/bin/env bash
#
# Fail if a file that's tracked, or that any commit in the current branch's
# history added or changed, is of a type that's never committed, such as
# *.pdf or *.csv: one on jetstream's list, or one the repo adds, that the
# repo has no exception for (jetstream.forbid_file_types).

set -euo pipefail

if [[ $# != 0 ]]; then
    echo "usage: $(basename "$0")" >&2
    exit 1
fi

# The tools this script runs are installed next to it, in .venv/bin.
bin_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

lists="$(mktemp -d)"
trap 'rm -rf "${lists}"' EXIT

git ls-files -z > "${lists}/tracked"

# Each commit, and the files it added or changed. -c lists only what a merge
# commit itself changed, not what it merged, which has commits of its own.
# diff-tree, unlike git log, ignores the user's settings for showing commits.
: > "${lists}/history"
if git rev-parse --verify --quiet HEAD > /dev/null; then # false before the first commit
    git rev-list HEAD | git diff-tree --stdin --root -r -c --no-renames --diff-filter=d -z > "${lists}/history"
fi

"${bin_dir}/python" -m jetstream.forbid_file_types "${lists}/tracked" "${lists}/history"
