"""Database-level duplicate protection: the UNIQUE submission key.

The session token stops a form that is sent again after it was saved. These tests
cover what the session cannot: copies of one form that are processed at the same
time, which all carry the same unused token. The database accepts only one row per
submission key; every other copy gets the original reference.
"""

import hashlib
import re
import threading

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

import database
import security
from app import create_app
from services import RegistrationSaveError, SaveResult, create_registration
from support import VALID_FORM, form_tokens

REFERENCE = re.compile(r"WIT-[A-Z2-9]{8}")
DUPLICATE = "No second registration was created."
VALUES = {key: VALID_FORM[key] for key in ("first_name", "last_name", "email")} | {
    "campus": "calgary",
    "school": "it",
    "program": "networking",
}
SESSION_COOKIE = "wit_registration_session"


def test_record_stores_a_hash_of_the_token_not_the_token(client, submit, registrations):
    token = form_tokens(client)["submission_token"]
    submit(submission_token=token)
    [record] = registrations.all()
    assert record.submission_key == hashlib.sha256(token.encode()).hexdigest()
    assert token not in record.submission_key


def test_submission_key_requires_a_token_in_the_session(app):
    with app.test_request_context():
        with pytest.raises(RuntimeError):
            security.submission_key()


def test_same_key_twice_returns_the_original_reference(app, registrations):
    with app.app_context():
        factory = database.get_session_factory()
        first = create_registration(factory, VALUES, "k" * 64)
        again = create_registration(factory, VALUES, "k" * 64)
    assert first.created is True
    assert again == SaveResult(first.reference, created=False)
    assert registrations.count() == 1


def test_different_keys_create_separate_registrations(app, registrations):
    # Same person and details, two separate forms: both are legitimate registrations.
    with app.app_context():
        factory = database.get_session_factory()
        first = create_registration(factory, VALUES, "a" * 64)
        second = create_registration(factory, VALUES, "b" * 64)
    assert first.created and second.created
    assert first.reference != second.reference
    assert registrations.count() == 2


def test_other_constraint_failures_are_not_treated_as_duplicates(app, registrations):
    # A NOT NULL violation is also an IntegrityError, but no row with this key
    # exists, so it must end as a failed save, never as "already registered".
    with app.app_context():
        factory = database.get_session_factory()
        with pytest.raises(RegistrationSaveError):
            create_registration(factory, VALUES | {"first_name": None}, "n" * 64)
    assert registrations.count() == 0


def test_unrelated_database_errors_are_raised(app, registrations):
    with app.app_context():
        with database.get_engine().begin() as connection:
            connection.execute(text("DROP TABLE registrations"))
        with pytest.raises(OperationalError):
            create_registration(database.get_session_factory(), VALUES, "e" * 64)


def test_concurrent_saves_with_one_key_create_one_record(tmp_path):
    """Real threads against a SQLite file: one row, one reference for everybody."""
    app = create_app("testing", {"DATABASE_URL": f"sqlite:///{tmp_path / 'race.db'}"})
    copies = 8
    barrier = threading.Barrier(copies)
    results, errors = [], []

    def save():
        try:
            with app.app_context():
                factory = database.get_session_factory()
                barrier.wait(timeout=10)
                results.append(create_registration(factory, VALUES, "r" * 64))
        except Exception as exc:  # noqa: BLE001 - reported by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=save) for _ in range(copies)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert errors == []
    assert len(results) == copies
    assert sum(result.created for result in results) == 1
    assert len({result.reference for result in results}) == 1
    with app.app_context(), database.get_engine().connect() as connection:
        assert connection.execute(text("SELECT COUNT(*) FROM registrations")).scalar() == 1


def test_copy_sent_before_the_first_response_shows_the_original(client, registrations):
    """A second copy that left the browser before the first response arrived.

    It carries the old session cookie, in which the token is still unused, so the
    session check passes. The database constraint stops the second record.
    """
    data = {**VALID_FORM, **form_tokens(client)}
    cookie_before = client.get_cookie(SESSION_COOKIE).value

    assert client.post("/register", data=data).status_code == 303
    first_page = client.get("/confirmation").get_data(as_text=True)
    original = REFERENCE.search(first_page).group(0)
    assert DUPLICATE not in first_page

    client.set_cookie(SESSION_COOKIE, cookie_before)  # the in-flight copy's cookie
    assert client.post("/register", data=data).status_code == 303
    page = client.get("/confirmation").get_data(as_text=True)
    assert DUPLICATE in page
    assert REFERENCE.search(page).group(0) == original
    assert registrations.count() == 1


def test_copy_from_another_session_cannot_reach_the_record(client, app, registrations):
    # Another browser cannot send this form's token: its session holds a different
    # token, so the request is refused as out of date and reveals nothing.
    data = {**VALID_FORM, **form_tokens(client)}
    client.post("/register", data=data)
    stranger = app.test_client()
    stranger_data = {**data, "csrf_token": form_tokens(stranger)["csrf_token"]}
    response = stranger.post("/register", data=stranger_data)
    assert response.status_code == 409
    assert not REFERENCE.search(response.get_data(as_text=True))
    assert registrations.count() == 1


def test_failed_save_keeps_the_token_and_saves_nothing(app, client, monkeypatch, registrations):
    # The insert fails inside the transaction: it is rolled back, the user sees
    # an error and the same form can be sent again successfully.
    data = {**VALID_FORM, **form_tokens(client)}
    real = create_registration

    def failing(*args, **kwargs):
        raise OperationalError("INSERT", {}, Exception("database unavailable"))

    monkeypatch.setattr("app.create_registration", failing)
    assert client.post("/register", data=data).status_code == 503
    assert registrations.count() == 0

    monkeypatch.setattr("app.create_registration", real)
    assert client.post("/register", data=data).status_code == 303
    assert registrations.count() == 1
