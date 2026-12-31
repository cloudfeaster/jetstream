#!/usr/bin/env bash
#
# Report each [tool.uv] constraint-dependencies entry that no longer changes
# what uv locks, and fail if there's one, so it's removed. A constraint is a
# floor, "foo>=1.2.3", and it's redundant once nothing the dependencies allow
# is older: a copy of the project with "foo<1.2.3" in its place can't lock. So
# is one for a package that's no longer in uv.lock.
# The trials never change the repo's own pyproject.toml and uv.lock.
#
# With --pull-request, remove the redundant ones instead of failing, and open a
# pull request for that, or update the open one; with none, close any open one.
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (run-bot-pull-request.sh).

set -euo pipefail

NAME="jetstream prune constraints"
BRANCH="jetstream/prune-constraints"

if [[ $# -gt 1 || ("${1:-}" != "" && "${1:-}" != --pull-request) ]]; then
    echo "usage: $(basename "$0") [--pull-request]" >&2
    exit 1
fi
pull_request="${1:-}"

# Close the open pull request, if there is one, since nothing is redundant.
close_pull_request() {
    if [[ -n "${pull_request}" ]]; then
        run-bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the ${NAME} workflow: every constraint is still needed."
    fi
}

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

# A file, not a pipe, so set -e stops the script if python fails.
python -I -m jetstream.prune constraints pyproject.toml > "${tmp}/entries"
constraints=()
while IFS= read -r constraint; do
    constraints+=("${constraint}")
done < "${tmp}/entries"

if [[ ${#constraints[@]} -eq 0 ]]; then
    echo "prune: no [tool.uv] constraint-dependencies to check"
    close_pull_request
    exit 0
fi

# The project without the entries found redundant so far, which each trial
# starts from: two entries can each be redundant only because of the other.
pruned="${tmp}/pruned"
mkdir "${pruned}"
cp pyproject.toml uv.lock "${pruned}/"
copy="${tmp}/project"
fresh_copy() {
    rm -rf "${copy}"
    mkdir "${copy}"
    cp "${pruned}/pyproject.toml" "${pruned}/uv.lock" "${copy}/"
}

# The copy must lock as it is, or every trial would fail for another reason.
fresh_copy
if ! uv lock --quiet --locked --directory "${copy}" 2> "${tmp}/log"; then
    cat "${tmp}/log" >&2
    echo "prune: a copy of pyproject.toml and uv.lock doesn't lock as it is, so nothing was checked" >&2
    exit 2
fi

redundant=()
for i in "${!constraints[@]}"; do
    fresh_copy
    index=$((i - ${#redundant[@]})) # in what's left
    inverse="$(python -I -m jetstream.prune invert-constraint "${copy}/pyproject.toml" "${index}")"
    package="${inverse%%<*}"
    locked="$(python -I -m jetstream.prune locked-version uv.lock "${package}")"
    if [[ -z "${locked}" ]]; then
        echo "prune: ${constraints[i]}: redundant, so remove it (uv.lock has no ${package})"
        redundant+=("${constraints[i]}")
        python -I -m jetstream.prune remove-constraint "${pruned}/pyproject.toml" "${index}"
    elif uv lock --quiet --directory "${copy}" 2> "${tmp}/log"; then
        echo "prune: ${constraints[i]}: still needed (${inverse} locks)"
    elif grep -q "No solution found" "${tmp}/log"; then
        echo "prune: ${constraints[i]}: redundant, so remove it (nothing the dependencies allow is older)"
        redundant+=("${constraints[i]}")
        python -I -m jetstream.prune remove-constraint "${pruned}/pyproject.toml" "${index}"
    else
        cat "${tmp}/log" >&2
        echo "prune: ${constraints[i]}: couldn't check it" >&2
        exit 2
    fi
done
if [[ ${#redundant[@]} -eq 0 ]]; then
    close_pull_request
    exit 0
elif [[ -z "${pull_request}" ]]; then
    exit 1
fi

cp "${pruned}/pyproject.toml" pyproject.toml
uv lock --quiet

title="chore: remove ${#redundant[@]} redundant uv constraints"
if [[ ${#redundant[@]} -eq 1 ]]; then
    title="chore: remove the redundant uv constraint ${redundant[0]}"
fi
{
    echo "Removes each \`[tool.uv] constraint-dependencies\` entry that no longer changes what uv locks, since nothing the dependencies allow is older, or they no longer need the package:"
    echo
    printf -- "- \`%s\`\n" "${redundant[@]}"
    echo
    echo "Opened by the \`jetstream-prune-constraints.yaml\` workflow, which resets \`${BRANCH}\` when the redundant entries change or \`main\` moves on, so don't push to it."
} > "${tmp}/body"
run-bot-pull-request.sh open "${NAME}" "${BRANCH}" "${title}" "${tmp}/body" pyproject.toml uv.lock
