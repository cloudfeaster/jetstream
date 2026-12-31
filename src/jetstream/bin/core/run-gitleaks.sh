#!/usr/bin/env bash
#
# Scan the repo's git history, and what's staged for the next commit, for
# secrets with gitleaks. Each finding is shown with its file and line, and the
# secret redacted. A false positive goes in the repo's .gitleaksignore.

set -euo pipefail

if [[ $# != 0 ]]; then
    echo "usage: $(basename "$0")" >&2
    exit 1
fi

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

status=0
gitleaks git --verbose --redact --no-banner --log-level=warn . || status=1
gitleaks git --pre-commit --staged --verbose --redact --no-banner --log-level=warn . || status=1
exit "${status}"
