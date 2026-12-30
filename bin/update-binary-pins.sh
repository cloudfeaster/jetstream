#!/usr/bin/env bash
#
# Bump every binary tool in binaries.toml that's behind its latest release
# (bin/update-binary.py --all), and commit the change, on top of the commit
# checked out, to the binary-pins/update branch, then open a pull request for
# it, or update the open one. With nothing to bump, close any open one. If a
# tool can't be bumped, the others still are, and the script then fails.
#
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (bin/bot-pull-request.sh).

set -euo pipefail

NAME="binary pins"
BRANCH="binary-pins/update"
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

if git diff --quiet HEAD -- "${PINS}"; then
    if [[ "${failed}" != 0 ]]; then
        # The open pull request may be for the tool that failed, so leave it.
        echo "*** ${NAME}: nothing was bumped, and a tool couldn't be" >&2
        exit 1
    fi
    echo "${NAME}: no pin is behind a release that's past the cooldown"
    bin/bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the binary pins workflow: no pin is behind a latest release that's past the cooldown."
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

bumps="$(sed 's/^/- /' "${tmp}/bumps")"
# (through a file, since Bash 3.2, which macOS has, can't parse a here-document
# with an odd number of apostrophes inside $(...))
cat > "${tmp}/body" << EOF
Bumps the binary tools pinned in \`${PINS}\` that are behind a release at least 7 days old:

${bumps}

Each SHA-256 is of the asset downloaded from the release, and matches the checksums file the project publishes. Each tool's license file is the same as in the version pinned before.

Opened by the \`binary-pins.yaml\` workflow, which resets \`${BRANCH}\` when there's a newer release or \`main\` moves on, so don't push to it.
EOF

bin/bot-pull-request.sh open "${NAME}" "${BRANCH}" "${want}" "${tmp}/body" "${PINS}"
exit "${failed}"
