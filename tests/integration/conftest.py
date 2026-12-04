from pathlib import Path

import pytest

import package_app


@pytest.fixture(scope="session")
def packages(tmp_path_factory) -> dict[str, Path]:
    """Build and verify both deployment packages once per test session."""
    output = tmp_path_factory.mktemp("packages")
    built = {}
    for app in package_app.APPS:
        package = package_app.build(app, output)
        assert package_app.verify(app, package) == [], app
        built[app] = package
    return built
