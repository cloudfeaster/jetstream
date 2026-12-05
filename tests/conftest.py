"""Shared test setup."""

import os
import subprocess

import pytest


def pytest_configure(config: pytest.Config) -> None:  # noqa: ARG001 (pytest's hook signature)
    """Drop the variables that point git at a repo, so the tests' git commands use the repos they build.

    git sets some for its hooks: under ``git commit -a``, ``GIT_INDEX_FILE`` names a
    temporary index of the repo being committed, and the ``unit-tests`` hook runs the
    tests with it.
    """
    names: list[str] = subprocess.run(["git", "rev-parse", "--local-env-vars"], capture_output=True, text=True, check=True).stdout.split()  # noqa: S607 (git from PATH, as people run it)
    for name in names:
        os.environ.pop(name, None)
