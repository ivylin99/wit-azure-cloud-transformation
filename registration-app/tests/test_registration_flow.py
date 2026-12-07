import logging

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

import app as app_module
import database
from services import RegistrationSaveError, SaveResult, create_registration


def test_valid_registration_is_saved_to_sqlite(submit, registrations):
    response = submit()
    assert response.status_code == 303
    assert response.headers["Location"] == "/confirmation"

    [record] = registrations.all()
    assert record.id == 1
    assert record.first_name == "Avery"
    assert record.last_name == "Testcase"
    assert record.email == "avery.testcase@example.com"
    assert (record.campus, record.school, record.program) == ("calgary", "it", "cloud-computing")
    assert record.reference.startswith("WIT-") and len(record.reference) == 12
    assert record.created_at is not None


def test_confirmation_page_shows_reference_and_summary(submit, registrations):
    html = submit(follow_redirects=True).get_data(as_text=True)
    record = registrations.all()[0]
    assert "Your registration has been submitted" in html
    assert record.reference in html
    assert "Calgary (main campus)" in html
    assert "Cloud computing" in html
    assert "not an offer of admission" in html
    assert "No confirmation email is sent" in html
    assert "Submit another registration" in html


def test_refreshing_confirmation_does_not_create_another_record(client, submit, registrations):
    submit()
    first = client.get("/confirmation")
    second = client.get("/confirmation")
    assert first.status_code == second.status_code == 200
    assert registrations.count() == 1


def test_confirmation_without_registration_redirects_to_form(client):
    response = client.get("/confirmation")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_confirmation_is_tied_to_the_browser_session(app, submit):
    submit()
    other_browser = app.test_client()
    assert other_browser.get("/confirmation").status_code == 302


def test_no_route_exposes_records_by_reference(client, submit, registrations):
    submit()
    reference = registrations.all()[0].reference
    for path in (f"/confirmation/{reference}", f"/registration/{reference}", f"/?ref={reference}"):
        assert reference not in client.get(path).get_data(as_text=True)


def test_missing_fields_are_rejected_and_nothing_saved(submit, registrations):
    response = submit(first_name="", email="", program=None)
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "There are 3 problems with your registration" in html
    assert "Enter your first name." in html
    assert "Enter your email address." in html
    assert "Select a program." in html
    assert registrations.count() == 0


def test_invalid_email_is_rejected(submit, registrations):
    response = submit(email="not-an-email")
    assert response.status_code == 400
    assert "name@example.com" in response.get_data(as_text=True)
    assert registrations.count() == 0


@pytest.mark.parametrize(
    ("field", "value"),
    [("campus", "vancouver"), ("school", "magic"), ("program", "astrophysics")],
)
def test_values_outside_allowlist_are_rejected(submit, registrations, field, value):
    response = submit(**{field: value})
    assert response.status_code == 400
    assert "from the list" in response.get_data(as_text=True)
    assert registrations.count() == 0


def test_mismatched_school_and_program_is_rejected(submit, registrations):
    response = submit(school="hospitality", program="accounting")
    assert response.status_code == 400
    assert "different school" in response.get_data(as_text=True)
    assert registrations.count() == 0


def test_values_are_preserved_after_validation_error(submit):
    html = submit(email="bad", first_name="Zoë").get_data(as_text=True)
    assert 'value="Zoë"' in html
    assert 'value="bad"' in html
    assert '<option value="calgary" selected>' in html
    assert '<option value="cloud-computing" selected>' in html
    assert 'aria-invalid="true"' in html


def test_references_are_unique_across_registrations(submit, registrations):
    for index in range(20):
        assert submit(email=f"student{index}@example.com").status_code == 303
    references = [record.reference for record in registrations.all()]
    assert len(references) == len(set(references)) == 20


def test_duplicate_reference_is_retried(app, registrations):
    references = iter(["WIT-AAAAAAAA", "WIT-AAAAAAAA", "WIT-BBBBBBBB"])
    values = {
        "first_name": "Avery",
        "last_name": "Testcase",
        "email": "avery@example.com",
        "campus": "calgary",
        "school": "it",
        "program": "networking",
    }
    with app.app_context():
        factory = database.get_session_factory()
        first = create_registration(factory, values, "a" * 64, lambda: next(references))
        assert first == SaveResult("WIT-AAAAAAAA", created=True)
        # A different form: the first reference collides (UNIQUE constraint), then succeeds.
        second = create_registration(factory, values, "b" * 64, lambda: next(references))
        assert second == SaveResult("WIT-BBBBBBBB", created=True)
    assert [r.reference for r in registrations.all()] == ["WIT-AAAAAAAA", "WIT-BBBBBBBB"]


def test_gives_up_when_no_unique_reference_available(app, registrations):
    values = {
        "first_name": "Avery",
        "last_name": "Testcase",
        "email": "avery@example.com",
        "campus": "calgary",
        "school": "it",
        "program": "networking",
    }
    with app.app_context():
        factory = database.get_session_factory()
        create_registration(factory, values, "a" * 64, lambda: "WIT-SAMESAME")
        with pytest.raises(RegistrationSaveError):
            create_registration(factory, values, "b" * 64, lambda: "WIT-SAMESAME")
    assert registrations.count() == 1


def test_database_failure_does_not_show_success(app, client, submit, caplog):
    # A real database error: the table disappears after the form was loaded.
    with app.app_context():
        with database.get_engine().begin() as connection:
            connection.execute(text("DROP TABLE registrations"))

    with caplog.at_level(logging.ERROR):
        response = submit()
    html = response.get_data(as_text=True)

    assert response.status_code == 503
    assert "We could not save your registration" in html
    assert "Your registration has been submitted" not in html
    assert 'value="avery.testcase@example.com"' in html  # form preserved for retry
    assert client.get("/confirmation").status_code == 302  # no confirmation available
    assert "OperationalError" in caplog.text
    assert "avery.testcase@example.com" not in caplog.text  # no personal data logged
    assert "DROP TABLE" not in html and "sqlite" not in html.lower()  # no internals exposed


def test_failed_commit_shows_no_success(monkeypatch, submit, registrations):
    def failing_create(*_args, **_kwargs):
        raise OperationalError("INSERT ...", {}, Exception("database is locked"))

    monkeypatch.setattr(app_module, "create_registration", failing_create)
    response = submit()
    assert response.status_code == 503
    assert "database is locked" not in response.get_data(as_text=True)
    assert registrations.count() == 0
