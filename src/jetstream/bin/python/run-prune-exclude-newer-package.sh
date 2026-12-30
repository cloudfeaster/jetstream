#!/usr/bin/env bash
#
# Report each [tool.uv] exclude-newer-package override that no longer changes
# what uv locks, and fail if there's one, so it's removed. An override lets a
# package past the exclude-newer cooldown, and it's redundant once the version
# it let in has cleared the cooldown: a copy of the project without it locks
# the same version. The trials never change the repo's own pyproject.toml and
# uv.lock.
#
# With --pull-request, remove the redundant ones instead of failing, and open a
# pull request for that, or update the open one; with none, close any open one.
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (run-bot-pull-request.sh).

set -euo pipefail

NAME="jetstream prune exclude-newer-package"
BRANCH="jetstream/prune-exclude-newer-package"

if [[ $# -gt 1 || ("${1:-}" != "" && "${1:-}" != --pull-request) ]]; then
    echo "usage: $(basename "$0") [--pull-request]" >&2
    exit 1
fi
pull_request="${1:-}"

# Close the open pull request, if there is one, since nothing is redundant.
close_pull_request() {
    if [[ -n "${pull_request}" ]]; then
        run-bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the ${NAME} workflow: every override is still needed."
    fi
}

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

# A file, not a pipe, so set -e stops the script if python fails.
python -I -m jetstream.prune exclude-newer-packages pyproject.toml > "${tmp}/entries"
packages=()
while IFS= read -r package; do
    packages+=("${package}")
done < "${tmp}/entries"

if [[ ${#packages[@]} -eq 0 ]]; then
    echo "prune: no [tool.uv] exclude-newer-package overrides to check"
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
for package in "${packages[@]}"; do
    fresh_copy
    locked="$(python -I -m jetstream.prune locked-version uv.lock "${package}")"
    python -I -m jetstream.prune remove-exclude-newer-package "${copy}/pyproject.toml" "${package}"
    if uv lock --quiet --directory "${copy}" 2> "${tmp}/log"; then
        without="$(python -I -m jetstream.prune locked-version "${copy}/uv.lock" "${package}")"
        if [[ "${without}" == "${locked}" ]]; then
            echo "prune: ${package}: redundant, so remove it (${locked:-it} locks without it)"
            redundant+=("${package}")
            cp "${copy}/pyproject.toml" "${copy}/uv.lock" "${pruned}/"
        else
            echo "prune: ${package}: still needed (without it, ${without:-none} locks instead of ${locked})"
        fi
    elif grep -q "No solution found" "${tmp}/log"; then
        echo "prune: ${package}: still needed (without it, nothing locks)"
    else
        cat "${tmp}/log" >&2
        echo "prune: ${package}: couldn't check it" >&2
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

title="chore: remove ${#redundant[@]} redundant exclude-newer-package overrides"
if [[ ${#redundant[@]} -eq 1 ]]; then
    title="chore: remove the redundant exclude-newer-package override for ${redundant[0]}"
fi
{
    echo "Removes each \`[tool.uv] exclude-newer-package\` override that no longer changes what uv locks, since the version it let in has cleared the cooldown:"
    echo
    printf -- "- \`%s\`\n" "${redundant[@]}"
    echo
    echo "Opened by the \`jetstream-prune-exclude-newer-package.yaml\` workflow, which resets \`${BRANCH}\` when the redundant entries change or \`main\` moves on, so don't push to it."
} > "${tmp}/body"
run-bot-pull-request.sh open "${NAME}" "${BRANCH}" "${title}" "${tmp}/body" pyproject.toml uv.lock
