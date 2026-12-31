#!/usr/bin/env bash
#
# Report each trivy exception that no longer matches a finding, and fail if
# there's one, so it's removed rather than waiting for its exp: date. trivy
# scans once with no exceptions; an unexpired entry in .trivyignore whose ID
# isn't among the findings' IDs (VulnerabilityID or VendorIDs) is redundant.
# In jetstream itself, .jetstream/trivyignore is checked too; in any other
# repo it's jetstream's, so it's left out.
#
# With --pull-request, remove the redundant ones instead of failing, and open a
# pull request for that, or update the open one; with none, close any open one.
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (run-bot-pull-request.sh).

set -euo pipefail

NAME="jetstream prune trivyignore"
BRANCH="jetstream/prune-trivyignore"

if [[ $# -gt 1 || ("${1:-}" != "" && "${1:-}" != --pull-request) ]]; then
    echo "usage: $(basename "$0") [--pull-request]" >&2
    exit 1
fi
pull_request="${1:-}"

# Close the open pull request, if there is one, since nothing is redundant.
close_pull_request() {
    if [[ -n "${pull_request}" ]]; then
        run-bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the ${NAME} workflow: every trivy exception is still needed."
    fi
}

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

files=(.trivyignore)
if [[ -f pyproject.toml ]] && grep -qx 'name = "cloudfeaster-jetstream"' pyproject.toml; then
    files=(.jetstream/trivyignore .trivyignore)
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
            continue  # expired, so trivy already ignores it
        fi
        entries+=("${exceptions} ${id}")
    done < "${exceptions}"
done

if [[ ${#entries[@]} -eq 0 ]]; then
    echo "prune: no trivy exceptions to check"
    close_pull_request
    exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT
# --exit-code 0, so a finding isn't a failure, and an empty ignore file, so
# every finding is reported.
trivy fs --quiet --config .trivy.yaml --ignorefile /dev/null --exit-code 0 --format json --output "${tmp}/report.json" .
jq -r '.Results[]?.Vulnerabilities[]? | .VulnerabilityID, (.VendorIDs // [])[]' "${tmp}/report.json" > "${tmp}/found"

redundant=()
for entry in "${entries[@]}"; do
    id="${entry#* }"
    if grep -qxF "${id}" "${tmp}/found"; then
        echo "prune: ${entry%% *}: ${id}: still needed"
    else
        echo "prune: ${entry%% *}: ${id}: redundant, so remove it (trivy no longer finds it)"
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
        exceptions="src/jetstream/files/core/${exceptions}"
        type="fix"
    fi
    python -I -m jetstream.prune remove-exception "${exceptions}" "${entry#* }"
done
if [[ "${type}" == fix ]]; then
    jetstream sync
fi
git diff --name-only HEAD -- "${files[@]}" src/jetstream/files/core/.jetstream > "${tmp}/changed"
paths=()
while IFS= read -r path; do
    paths+=("${path}")
done < "${tmp}/changed"

title="${type}: remove ${#redundant[@]} redundant trivy exceptions"
if [[ ${#redundant[@]} -eq 1 ]]; then
    title="${type}: remove the redundant trivy exception for ${redundant[0]#* }"
fi
{
    echo "Removes each trivy exception that no longer matches anything trivy finds:"
    echo
    cat "${tmp}/removed"
    echo
    echo "Opened by the \`jetstream-prune-trivyignore.yaml\` workflow, which resets \`${BRANCH}\` when the redundant exceptions change or \`main\` moves on, so don't push to it."
} > "${tmp}/body"
run-bot-pull-request.sh open "${NAME}" "${BRANCH}" "${title}" "${tmp}/body" "${paths[@]}"
