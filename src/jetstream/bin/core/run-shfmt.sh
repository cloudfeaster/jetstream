#!/usr/bin/env bash
#
# Check how every tracked *.sh file is formatted with shfmt, showing a diff of
# what it would change. With --write, rewrite the files to match instead.

set -euo pipefail

# jetstream's style: 4-space indents, indented case items, a space after a
# redirect operator, and alignment padding (such as two spaces before a
# comment) left as written
STYLE=(--indent 4 --case-indent --space-redirects --keep-padding)

mode=--diff
if [[ $# == 1 && "$1" == --write ]]; then
    mode=--write
elif [[ $# != 0 ]]; then
    echo "usage: $(basename "$0") [--write]" >&2
    exit 1
fi

# The tools this script runs are installed next to it, in .venv/bin.
PATH="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd):${PATH}"
toplevel="$(git rev-parse --show-toplevel)"
cd "${toplevel}"

file_list="$(mktemp)"
trap 'rm -f "${file_list}"' EXIT
git ls-files -z -- '*.sh' > "${file_list}"

files=()
while IFS= read -r -d '' file; do
    files+=("${file}")
done < "${file_list}"

if [[ ${#files[@]} -eq 0 ]]; then
    exit 0
fi

shfmt "${mode}" "${STYLE[@]}" -- "${files[@]}"
