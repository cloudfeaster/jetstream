#!/usr/bin/env bash
#
# Run the repo's tests marked integration, the ones run-unit-tests.sh leaves
# out, for the integration-tests hook. It runs them in parallel, with a
# pytest-xdist worker per CPU, reports how long each took, and passes when the
# repo has none. Where nvidia-smi sees no GPU, such as on a GitHub runner,
# it leaves out the tests marked gpu, and says so. Where there is one, those
# tests all run in one worker, so they don't compete for the GPU's memory.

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

# nvidia-smi -L exits 0 only when the Nvidia driver sees a GPU. ONNX Runtime's
# providers can't tell: onnxruntime-gpu lists CUDAExecutionProvider whenever
# its libraries are installed, with or without a device.
markers="integration"
if ! nvidia-smi -L > /dev/null 2>&1; then
    echo "no GPU found (nvidia-smi -L): leaving out the tests marked gpu" >&2
    markers="integration and not gpu"
fi

status=0
pytest -m "${markers}" --durations=0 -n auto -p jetstream.pytest_gpu_group --dist loadgroup || status=$?
if [[ "${status}" -eq "${NO_TESTS_COLLECTED}" ]]; then
    exit 0
fi
exit "${status}"
