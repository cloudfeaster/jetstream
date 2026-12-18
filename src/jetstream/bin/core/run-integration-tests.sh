#!/usr/bin/env bash
#
# Run the repo's tests marked integration, the ones run-unit-tests.sh leaves
# out: jetstream-lint.yaml runs them after the hooks. It runs them in parallel,
# with a pytest-xdist worker per CPU, reports how long each took, and passes when
# the repo has none.

set -euo pipefail

if [[ $# != 0 ]]; then
    echo "usage: $(basename "$0")" >&2
    exit 1
fi

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

# pytest's exit status when it collects no tests
NO_TESTS_COLLECTED=5

status=0
pytest -m integration --durations=0 -n auto || status=$?
if [[ "${status}" -eq "${NO_TESTS_COLLECTED}" ]]; then
    exit 0
fi
exit "${status}"
