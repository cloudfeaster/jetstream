#!/usr/bin/env bash
#
# Report each pip-audit exception that no longer matches a finding, and fail
# if there's one, so it's removed rather than waiting for its exp: date.
# pip-audit audits uv.lock once with no exceptions, as run-pip-audit.sh does;
# an unexpired entry in .pip-audit-ignore whose ID isn't among the findings'
# IDs and aliases is redundant. In jetstream itself,
# .jetstream/pip-audit-ignore is checked too; in any other repo it's
# jetstream's, so it's left out.
#
# With --pull-request, remove the redundant ones instead of failing, and open a
# pull request for that, or update the open one; with none, close any open one.
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (run-bot-pull-request.sh).

set -euo pipefail

NAME="jetstream prune pip-audit-ignore"
BRANCH="jetstream/prune-pip-audit-ignore"

if [[ $# -gt 1 || ("${1:-}" != "" && "${1:-}" != --pull-request) ]]; then
    echo "usage: $(basename "$0") [--pull-request]" >&2
    exit 1
fi
pull_request="${1:-}"

# Close the open pull request, if there is one, since nothing is redundant.
close_pull_request() {
    if [[ -n "${pull_request}" ]]; then
        run-bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the ${NAME} workflow: every pip-audit exception is still needed."
    fi
}

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

files=(.pip-audit-ignore)
if grep -qx 'name = "cloudfeaster-jetstream"' pyproject.toml; then
    files=(.jetstream/pip-audit-ignore .pip-audit-ignore)
fi

today="$(date -u +%F)"
entries=()
for exceptions in "${files[@]}"; do
    if [[ ! -f "${exceptions}" ]]; then
        continue
    fi
    while read -r id expires _ || [[ -n "${id}" ]]; do
        if [[ -z "${id}" || "${id}" == \#* ]]; then
            continue
        fi
        if [[ "${expires}" =~ ^exp:([0-9]{4}-[0-9]{2}-[0-9]{2})$ && ! "${today}" < "${BASH_REMATCH[1]}" ]]; then
            continue  # expired, so run-pip-audit.sh already ignores it
        fi
        entries+=("${exceptions} ${id}")
    done < "${exceptions}"
done

if [[ ${#entries[@]} -eq 0 ]]; then
    echo "prune: no pip-audit exceptions to check"
    close_pull_request
    exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
uv export --quiet --frozen --all-groups --all-extras --no-emit-project --no-emit-package cloudfeaster-jetstream > "${tmp}/export.txt"
# without the packages from git or a local folder, as in run-pip-audit.sh
sed -E '\#^(-e |[./]|[^ ]+ @ ).*[^\\]$#d' "${tmp}/export.txt" > "${tmp}/requirements.txt"
# pip-audit exits 1 when it finds something, so only a missing report is a failure.
pip-audit --requirement "${tmp}/requirements.txt" --disable-pip --progress-spinner off --format json --output "${tmp}/report.json" || true
if [[ ! -s "${tmp}/report.json" ]]; then
    echo "prune: pip-audit didn't write a report, so nothing was checked" >&2
    exit 2
fi
jq -r '.dependencies[].vulns[]? | .id, .aliases[]' "${tmp}/report.json" > "${tmp}/found"

redundant=()
for entry in "${entries[@]}"; do
    id="${entry#* }"
    if grep -qxF "${id}" "${tmp}/found"; then
        echo "prune: ${entry%% *}: ${id}: still needed"
    else
        echo "prune: ${entry%% *}: ${id}: redundant, so remove it (pip-audit no longer finds it)"
        redundant+=("${entry}")
    fi
done
if [[ ${#redundant[@]} -eq 0 ]]; then
    close_pull_request
    exit 0
elif [[ -z "${pull_request}" ]]; then
    exit 1
fi

type="chore"
for entry in "${redundant[@]}"; do
    exceptions="${entry%% *}"
    echo "- \`${entry#* }\`, in \`${exceptions}\`" >> "${tmp}/removed"
    if [[ "${exceptions}" == .jetstream/* ]]; then
        # jetstream sync writes this one, from its source, which ships: a fix.
        exceptions="src/jetstream/files/python/${exceptions}"
        type="fix"
    fi
    python -I -m jetstream.prune remove-exception "${exceptions}" "${entry#* }"
done
if [[ "${type}" == fix ]]; then
    jetstream sync
fi
git diff --name-only HEAD -- "${files[@]}" src/jetstream/files/python/.jetstream > "${tmp}/changed"
paths=()
while IFS= read -r path; do
    paths+=("${path}")
done < "${tmp}/changed"

title="${type}: remove ${#redundant[@]} redundant pip-audit exceptions"
if [[ ${#redundant[@]} -eq 1 ]]; then
    title="${type}: remove the redundant pip-audit exception for ${redundant[0]#* }"
fi
{
    echo "Removes each pip-audit exception that no longer matches anything pip-audit finds:"
    echo
    cat "${tmp}/removed"
    echo
    echo "Opened by the \`jetstream-prune-pip-audit-ignore.yaml\` workflow, which resets \`${BRANCH}\` when the redundant exceptions change or \`main\` moves on, so don't push to it."
} > "${tmp}/body"
run-bot-pull-request.sh open "${NAME}" "${BRANCH}" "${title}" "${tmp}/body" "${paths[@]}"
