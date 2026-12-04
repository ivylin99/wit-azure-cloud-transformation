import pytest

from app import create_app
from config import get_config


@pytest.fixture
def client():
    return create_app("testing").test_client()


def test_home_page_loads(client):
    assert client.get("/").status_code == 200


def test_health_endpoint(client):
    assert client.get("/health").get_json() == {"status": "ok"}


def test_testing_config_uses_in_memory_sqlite():
    assert get_config("testing").DATABASE_URL == "sqlite:///:memory:"


def test_unknown_environment_is_rejected():
    with pytest.raises(ValueError):
        get_config("staging")
