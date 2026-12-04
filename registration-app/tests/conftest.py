import pytest
from sqlalchemy import func, select

import database
from app import create_app
from models import Registration
from support import CSRF_INPUT, VALID_FORM, form_tokens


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
    """Load the form and POST it; keyword arguments override VALID_FORM or token fields.

    Each call loads a fresh form first, like a user starting a new registration.
    Use `resubmit` to send exactly the same form data again.
    """
    last = {}

    def _submit(follow_redirects=False, **overrides):
        data = {**VALID_FORM, **form_tokens(client), **overrides}
        data = {key: value for key, value in data.items() if value is not None}
        last.clear()
        last.update(data)
        return client.post("/register", data=data, follow_redirects=follow_redirects)

    def _resubmit(follow_redirects=False, **overrides):
        data = {**last, **overrides}
        return client.post("/register", data=data, follow_redirects=follow_redirects)

    _submit.resubmit = _resubmit
    _submit.last = last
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
