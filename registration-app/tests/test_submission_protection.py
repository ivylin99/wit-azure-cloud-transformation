"""One-time submission token and the 30-minute confirmation lifetime."""

import re
from datetime import timedelta

import pytest
from sqlalchemy.exc import OperationalError

import app as app_module
from app import create_app
from support import VALID_FORM, form_tokens

REFERENCE = re.compile(r"WIT-[A-Z2-9]{8}")
STALE = "This form was already submitted or is out of date"
DUPLICATE = "No second registration was created."


@pytest.fixture
def clock(monkeypatch):
    """A controllable clock for the confirmation lifetime."""
    now = {"value": 1_800_000_000}
    monkeypatch.setattr(app_module, "current_time", lambda: now["value"])
    return now


def confirmation_reference(client):
    response = client.get("/confirmation")
    if response.status_code != 200:
        return None
    return REFERENCE.search(response.get_data(as_text=True)).group(0)


# ---------- Duplicate submissions ----------


def test_form_contains_a_submission_token(client):
    html = client.get("/").get_data(as_text=True)
    assert re.search(r'name="submission_token" value="[^"]{16,}"', html)


def test_resubmitting_a_saved_form_shows_the_original_confirmation(client, submit, registrations):
    assert submit().status_code == 303
    original = confirmation_reference(client)

    again = submit.resubmit()
    assert again.status_code == 303
    assert again.headers["Location"].endswith("/confirmation")
    assert registrations.count() == 1

    page = client.get("/confirmation").get_data(as_text=True)
    assert DUPLICATE in page
    assert original in page
    # The notice is shown once only
    assert DUPLICATE not in client.get("/confirmation").get_data(as_text=True)


def test_repeated_resubmissions_never_create_records(submit, registrations):
    submit()
    for _ in range(5):
        assert submit.resubmit().status_code == 303
    assert registrations.count() == 1


def test_invalid_form_can_be_corrected_and_resubmitted(submit, registrations):
    assert submit(email="not-an-email").status_code == 400
    assert submit.resubmit(email="corrected@example.com").status_code == 303
    assert registrations.count() == 1
    assert registrations.all()[0].email == "corrected@example.com"


def test_database_failure_does_not_use_up_the_token(monkeypatch, submit, registrations):
    def failing_registration(*_args, **_kwargs):
        raise OperationalError("INSERT", {}, Exception("database unavailable"))

    monkeypatch.setattr(app_module, "create_registration", failing_registration)
    assert submit().status_code == 503
    monkeypatch.undo()
    assert submit.resubmit().status_code == 303
    assert registrations.count() == 1


@pytest.mark.parametrize("token", [None, "", "forged-or-old-token"])
def test_missing_or_unknown_token_saves_nothing(submit, registrations, token):
    response = submit(submission_token=token)
    assert response.status_code == 409
    html = response.get_data(as_text=True)
    assert STALE in html
    assert 'value="Avery"' in html  # values are kept for review
    assert registrations.count() == 0


def test_stale_form_can_be_sent_again_with_its_new_token(client, submit, registrations):
    response = submit(submission_token="old-token")
    new_token = re.search(
        r'name="submission_token" value="([^"]+)"', response.get_data(as_text=True)
    )
    assert submit.resubmit(submission_token=new_token.group(1)).status_code == 303
    assert registrations.count() == 1


def test_a_new_form_after_saving_allows_another_registration(client, submit, registrations):
    submit()
    first = confirmation_reference(client)
    assert submit(first_name="Morgan").status_code == 303  # fresh form, fresh token
    assert registrations.count() == 2
    assert confirmation_reference(client) != first


def test_stale_form_with_errors_shows_errors_and_saves_nothing(submit, registrations):
    response = submit(submission_token="old-token", email="bad@")
    assert response.status_code == 409
    html = response.get_data(as_text=True)
    assert STALE in html
    assert "Enter an email address in the format name@example.com." in html
    assert registrations.count() == 0


def test_tokens_are_bound_to_the_browser_session(app, submit, registrations):
    submit()
    used_token = submit.last["submission_token"]
    other_browser = app.test_client()
    html = other_browser.get("/").get_data(as_text=True)
    own_csrf = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    response = other_browser.post(
        "/register",
        data={**VALID_FORM, "csrf_token": own_csrf, "submission_token": used_token},
    )
    assert response.status_code == 409
    assert registrations.count() == 1


# ---------- Confirmation lifetime ----------


def test_confirmation_available_within_30_minutes(client, submit, clock):
    submit()
    clock["value"] += 30 * 60
    assert confirmation_reference(client) is not None


def test_confirmation_expires_after_30_minutes(client, submit, clock):
    submit()
    clock["value"] += 30 * 60 + 1
    response = client.get("/confirmation")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")
    # Expired data is removed from the session: going back in time does not revive it
    clock["value"] -= 60 * 60
    assert client.get("/confirmation").status_code == 302


def test_resubmitting_after_expiry_saves_nothing(client, submit, registrations, clock):
    submit()
    clock["value"] += 31 * 60
    response = submit.resubmit()
    assert response.status_code == 409
    assert registrations.count() == 1


def test_save_time_in_the_future_is_rejected(client, submit, clock):
    submit()
    clock["value"] -= 120  # session claims a save time two minutes ahead
    assert client.get("/confirmation").status_code == 302


def test_lifetime_comes_from_configuration(tmp_path, clock):
    app = create_app(
        "testing",
        {
            "DATABASE_URL": f"sqlite:///{tmp_path / 't.db'}",
            "CONFIRMATION_LIFETIME": timedelta(minutes=5),
        },
    )
    client = app.test_client()
    assert client.post("/register", data={**VALID_FORM, **form_tokens(client)}).status_code == 303
    clock["value"] += 5 * 60 + 1
    assert client.get("/confirmation").status_code == 302


def test_confirmation_page_states_its_lifetime(client, submit):
    submit()
    html = client.get("/confirmation").get_data(as_text=True)
    assert "available in this browser for 30 minutes" in html
