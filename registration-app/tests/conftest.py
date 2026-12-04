import re

import pytest
from sqlalchemy import func, select

import database
from app import create_app
from models import Registration

CSRF_INPUT = re.compile(r'name="csrf_token" value="([^"]+)"')

VALID_FORM = {
    "first_name": "Avery",
    "last_name": "Testcase",
    "email": "avery.testcase@example.com",
    "campus": "calgary",
    "school": "it",
    "program": "cloud-computing",
    "confirm": "yes",
}


@pytest.fixture
def app(tmp_path):
    """A fresh app per test, backed by its own temporary SQLite file.

    tmp_path is unique for every test and deleted by pytest afterwards, so tests
    are isolated from each other and from the development database.
    """
    return create_app(
        "testing",
        {"DATABASE_URL": f"sqlite:///{tmp_path / 'test-registrations.db'}"},
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def csrf_token(client):
    html = client.get("/").get_data(as_text=True)
    return CSRF_INPUT.search(html).group(1)


@pytest.fixture
def submit(client, csrf_token):
    """POST the registration form; keyword arguments override VALID_FORM fields."""

    def _submit(follow_redirects=False, **overrides):
        data = {**VALID_FORM, "csrf_token": csrf_token, **overrides}
        data = {key: value for key, value in data.items() if value is not None}
        return client.post("/register", data=data, follow_redirects=follow_redirects)

    return _submit


@pytest.fixture
def registrations(app):
    """Helpers to inspect the test database directly."""

    class Inspector:
        def count(self) -> int:
            with app.app_context(), database.get_session_factory()() as session:
                return session.scalar(select(func.count()).select_from(Registration))

        def all(self) -> list[Registration]:
            with app.app_context(), database.get_session_factory()() as session:
                return list(session.scalars(select(Registration).order_by(Registration.id)))

    return Inspector()
