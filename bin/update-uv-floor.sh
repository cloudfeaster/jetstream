#!/usr/bin/env bash
#
# Set the uv floor every repo gets from core to Dependabot's uv, if it needs
# changing (bin/check-uv-floor.py says when), and open a pull request for it
# from the uv-floor/update branch, or update the open one. With nothing to
# change, close any open one. Fail if the check can't tell.
#
# gh needs a token that can write contents and pull requests, in GH_TOKEN
# (bin/bot-pull-request.sh).

set -euo pipefail

NAME="uv floor"
BRANCH="uv-floor/update"
CORE="src/jetstream/parts/core/pyproject.toml"

if [[ $# != 0 ]]; then
    echo "usage: $(basename "$0")" >&2
    exit 1
fi

toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

tmp="$(mktemp -d)"
trap 'rm -rf "${tmp}"' EXIT

# "<raise|lower> <old version> <new version>", or nothing. A file, not a pipe,
# so set -e stops the script if the check fails.
bin/check-uv-floor.py --write > "${tmp}/change"
if [[ ! -s "${tmp}/change" ]]; then
    echo "${NAME}: it doesn't need changing"
    bin/bot-pull-request.sh close "${NAME}" "${BRANCH}" "Closed by the uv floor workflow: the floor on \`main\` doesn't need changing."
    exit 0
fi
read -r verb old new < "${tmp}/change"
echo "${NAME}: ${verb} it from ${old} to ${new}"

jetstream sync  # jetstream's own pyproject.toml has the floor too
uv lock

cat > "${tmp}/body" << EOF
Sets the uv floor every repo gets from core (\`[tool.uv] required-version\`) to ${new}, the uv in [dependabot-core's uv Dockerfile](https://github.com/dependabot/dependabot-core/blob/main/uv/Dockerfile). CONTRIBUTING.md, "Keeping the uv floor current", says when it changes, and why.

**Before merging, check that Dependabot already runs uv ${new} or newer.** GitHub can take a while to run what's in that Dockerfile, a floor above the uv it runs makes every Dependabot uv update fail, and \`jetstream lint\` can't catch that. In the Actions tab, open the latest "Dependabot Updates" run for uv, and look for \`Package manager uv, Info : uv X.Y.Z\` in its log.

Opened by the \`uv-floor.yaml\` workflow, which resets \`${BRANCH}\` when Dependabot's uv changes or \`main\` moves on, so don't push to it.
EOF
bin/bot-pull-request.sh open "${NAME}" "${BRANCH}" "fix: ${verb} the uv floor from ${old} to ${new}" "${tmp}/body" "${CORE}" pyproject.toml uv.lock
