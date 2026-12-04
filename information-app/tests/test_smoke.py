import pytest

from app import create_app


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_home_page_loads(client):
    assert client.get("/").status_code == 200


def test_health_endpoint(client):
    assert client.get("/health").get_json() == {"status": "ok"}
