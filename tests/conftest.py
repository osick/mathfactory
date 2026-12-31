"""Use libuv for TestClient when available (restricted socket environments)."""

import importlib.util

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client_for():
    def create(app, base_url="http://testserver"):
        return TestClient(
            app,
            base_url=base_url,
            backend_options={
                "use_uvloop": importlib.util.find_spec("uvloop") is not None
            },
        )

    return create


@pytest.fixture(autouse=True)
def _no_settings_left_over():
    """`mathfactory open` connects Settings to the provider client; a test
    must not leave that to the next one."""
    from mathfactory.partner import pi

    yield
    pi.configured = None
