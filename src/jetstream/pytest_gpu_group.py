"""A pytest plugin that runs the tests marked ``gpu`` in one pytest-xdist worker.

Every worker shares the GPU, so tests that use it at the same time can run it
out of memory. ``run-integration-tests.sh`` loads this plugin, and passes
``--dist loadgroup``, without which pytest-xdist ignores the groups.
"""

import pytest


@pytest.hookimpl(tryfirst=True)  # before pytest-xdist's own, which reads the groups
def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Put every test marked gpu in the same pytest-xdist group."""
    for item in items:
        if item.get_closest_marker("gpu") is not None:
            item.add_marker(pytest.mark.xdist_group("gpu"))
