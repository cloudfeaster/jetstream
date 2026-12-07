#!/usr/bin/env bash
#
# Set up this repo's development environment:
#
#   source cfg4dev.sh
#
# Written by `jetstream sync` (core pack). Put the repo's own setup in
# cfg4dev.local.sh, which this sources last.
#
# uv sync installs jetstream and every tool it pins into .venv, jetstream sync
# writes jetstream's files into the repo, and pre-commit install sets up the
# git hooks, which call the tools in .venv/bin.
#
# If the first uv sync fails, the rest is skipped. If another step fails, the
# rest still run, so a new clone gets its git hooks. Either way, the status is
# 1.

_jetstream_toplevel="$(git rev-parse --show-toplevel)" || return 1
pushd "${_jetstream_toplevel}" > /dev/null || return 1
unset _jetstream_toplevel

_jetstream_status=0

uv self update || true

if uv sync; then
    # activate this repo's .venv, even when another repo's is active, or
    # jetstream sync and the git hook would use that repo's tools (activate
    # deactivates the other one first)
    if [[ "${VIRTUAL_ENV:-}" != "${PWD}/.venv" ]]; then
        # shellcheck disable=SC1091
        source ./.venv/bin/activate
    fi

    # jetstream sync can change pyproject.toml (jetstream's keys), and then
    # .venv has to catch up.
    _jetstream_pyproject="$(cksum < pyproject.toml)"
    jetstream sync || _jetstream_status=1
    _jetstream_pyproject_synced="$(cksum < pyproject.toml)"
    if [[ "${_jetstream_pyproject_synced}" != "${_jetstream_pyproject}" ]]; then
        uv sync || _jetstream_status=1
    fi
    unset _jetstream_pyproject _jetstream_pyproject_synced

    # the website pack: Node is installed by hand, so say when it isn't the
    # major version .nvmrc names, which is the one CI uses
    if [[ -f .nvmrc ]]; then
        _jetstream_node="$(node --version 2> /dev/null || true)"
        _jetstream_node="${_jetstream_node#v}"
        if [[ "${_jetstream_node%%.*}" != "$(< .nvmrc)" ]]; then
            echo "*** cfg4dev.sh: .nvmrc says Node $(< .nvmrc), but node is ${_jetstream_node:-not installed}: install Node $(< .nvmrc) (with nvm, nvm install)" >&2
        fi
        unset _jetstream_node
    fi

    # a site with no package-lock.json, such as a new one, gets it here, as uv
    # sync writes uv.lock
    if [[ -f .nvmrc && -f package.json && ! -f package-lock.json ]]; then
        npm install --package-lock-only || _jetstream_status=1
    fi

    # the site's npm packages, when package-lock.json is newer than what's
    # installed (npm ci writes node_modules/.package-lock.json)
    if [[ -f .nvmrc && -f package-lock.json ]]; then
        if [[ ! package-lock.json -ot node_modules/.package-lock.json ]]; then
            npm ci || _jetstream_status=1
        fi
    fi

    # the apt packages the repo lists ([tool.jetstream] apt-packages), which
    # CI installs: on Debian or Ubuntu, say which aren't installed here
    if command -v dpkg-query > /dev/null; then
        if _jetstream_packages="$(jetstream apt-packages)"; then
            _jetstream_missing=""
            # each is a Debian package name (jetstream checks), so splitting
            # on whitespace is safe
            # shellcheck disable=SC2086
            for _jetstream_package in ${_jetstream_packages}; do
                # shellcheck disable=SC2016
                _jetstream_state="$(dpkg-query --show --showformat='${Status}' "${_jetstream_package}" 2> /dev/null || true)"
                if [[ "${_jetstream_state}" != "install ok installed" ]]; then
                    _jetstream_missing+=" ${_jetstream_package}"
                fi
            done
            if [[ -n "${_jetstream_missing}" ]]; then
                echo "*** cfg4dev.sh: [tool.jetstream] apt-packages lists packages that aren't installed: sudo apt-get install${_jetstream_missing}" >&2
                _jetstream_status=1
            fi
        else
            _jetstream_status=1
        fi
        unset _jetstream_packages _jetstream_missing _jetstream_package _jetstream_state
    fi

    # the pre-commit hook
    pre-commit install || _jetstream_status=1

    if [[ -f cfg4dev.local.sh ]]; then
        # shellcheck disable=SC1091
        source ./cfg4dev.local.sh || _jetstream_status=1
    fi
else
    _jetstream_status=1
fi

popd > /dev/null || return 1

if [[ "${_jetstream_status}" != 0 ]]; then
    unset _jetstream_status
    return 1
fi
unset _jetstream_status
