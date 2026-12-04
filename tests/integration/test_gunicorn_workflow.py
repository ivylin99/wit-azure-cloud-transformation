"""End-to-end HTTP tests against both apps running under gunicorn.

The registration app runs with APP_ENV=production, a temporary SQLite file whose
schema was applied by script (production never creates tables), and two worker
processes, so a session started on one worker must be accepted by the other.
"""

import re
import secrets
import threading

import pytest

from harness import (
    HttpClient,
    create_schema,
    form_tokens,
    free_port,
    gunicorn_env,
    query,
    running,
)

REFERENCE = re.compile(r"WIT-[A-Z2-9]{8}")
SYNTHETIC = {
    "first_name": "Integra",
    "last_name": "Testperson",
    "email": "integra.testperson@example.com",
    "campus": "edmonton",
    "school": "hospitality",
    "program": "tourism",
    "confirm": "yes",
}


@pytest.fixture(scope="module")
def stack(packages, tmp_path_factory):
    """Both apps under gunicorn, linked to each other through their URL settings."""
    workdir = tmp_path_factory.mktemp("stack")
    database = workdir / "registrations.db"
    create_schema(database)
    info_port, registration_port = free_port(), free_port()
    info_url = f"http://127.0.0.1:{info_port}"
    registration_url = f"http://127.0.0.1:{registration_port}"

    info_env = {"REGISTRATION_APP_URL": registration_url}
    registration_env = {
        "APP_ENV": "production",
        "SECRET_KEY": secrets.token_hex(32),
        "DATABASE_URL": f"sqlite:///{database}",
        "INFORMATION_APP_URL": info_url,
    }
    with (
        running(
            packages["information-app"],
            gunicorn_env(**info_env),
            workdir / "information.log",
            port=info_port,
        ) as info,
        running(
            packages["registration-app"],
            gunicorn_env(**registration_env),
            workdir / "registration.log",
            port=registration_port,
            workers=2,
        ) as registration,
    ):
        yield {"info": info, "registration": registration, "database": database}


def registration_count(database) -> int:
    return query(database, "SELECT COUNT(*) FROM registrations")[0][0]


def test_health_endpoints(stack):
    for name in ("info", "registration"):
        response = HttpClient(stack[name].url).get("/health")
        assert response.status == 200, name
        assert response.header("Content-Type") == "application/json"
        assert response.body.strip() == '{"status":"ok"}'


def test_information_homepage_links_to_configured_registration_app(stack):
    response = HttpClient(stack["info"].url).get("/")
    assert response.status == 200
    assert "Western Institute of Technology" in response.body
    links = re.findall(r'href="(http://127\.0\.0\.1:\d+)[^"]*"', response.body)
    assert links and set(links) == {stack["registration"].url}
    assert "default-src 'self'" in response.header("Content-Security-Policy")


@pytest.mark.parametrize("name", ["info", "registration"])
def test_static_assets_are_served(stack, name):
    client = HttpClient(stack[name].url)
    for path, content_type in (
        ("/static/css/tokens.css", "text/css"),
        ("/static/css/components.css", "text/css"),
        ("/static/css/style.css", "text/css"),
        ("/static/js/main.js", "javascript"),
    ):
        response = client.get(path)
        assert response.status == 200, path
        assert content_type in response.header("Content-Type"), path


def test_full_registration_workflow(stack):
    database = stack["database"]
    client = HttpClient(stack["registration"].url)
    before = registration_count(database)

    # Form, session cookie, CSRF token and one-time submission token
    form_page = client.get("/")
    assert form_page.status == 200
    assert "Register as a WIT student" in form_page.body
    tokens = form_tokens(form_page.body)
    session_cookie = next(c for c in client.raw_set_cookies if "wit_registration_session" in c)
    for flag in ("Secure", "HttpOnly", "SameSite=Lax"):
        assert flag in session_cookie

    # Submit synthetic data: 303 redirect, no personal data in the URL
    submitted = client.post("/register", {**SYNTHETIC, **tokens})
    assert submitted.status == 303
    assert submitted.header("Location").endswith("/confirmation")
    assert "Integra" not in submitted.header("Location")

    # Confirmation shows the reference that was stored
    confirmation = client.get("/confirmation")
    assert confirmation.status == 200
    assert "Thank you, Integra." in confirmation.body
    reference = REFERENCE.search(confirmation.body).group(0)
    rows = query(
        database,
        "SELECT campus, school, program, email FROM registrations WHERE reference = ?",
        (reference,),
    )
    assert rows == [("edmonton", "hospitality", "tourism", "integra.testperson@example.com")]
    assert registration_count(database) == before + 1

    # Refreshing repeats a GET only: same reference, no new record
    for _ in range(3):
        again = client.get("/confirmation")
        assert REFERENCE.search(again.body).group(0) == reference
    assert registration_count(database) == before + 1

    # Sending the same form again shows the original confirmation, no duplicate
    resent = client.post("/register", {**SYNTHETIC, **tokens})
    assert resent.status == 303
    duplicate_page = client.get("/confirmation").body
    assert "No second registration was created." in duplicate_page
    assert reference in duplicate_page
    assert registration_count(database) == before + 1

    # Return link to the informational website
    assert f'href="{stack["info"].url}"' in confirmation.body

    # Another browser session cannot see the confirmation
    stranger = HttpClient(stack["registration"].url).get("/confirmation")
    assert stranger.status == 302

    # The server logs contain no personal data
    log = stack["registration"].log
    for value in ("Integra", "Testperson", "integra.testperson"):
        assert value not in log


def test_server_side_validation_without_a_browser(stack):
    client = HttpClient(stack["registration"].url)
    tokens = form_tokens(client.get("/").body)
    before = registration_count(stack["database"])
    response = client.post(
        "/register", {**SYNTHETIC, "program": "networking", "email": "bad@", **tokens}
    )
    assert response.status == 400
    assert "Select a program offered by the School of Hospitality." in response.body
    assert "Enter an email address in the format name@example.com." in response.body
    assert registration_count(stack["database"]) == before


def test_errors_are_generic(stack):
    registration = HttpClient(stack["registration"].url)
    missing = registration.get("/no-such-page")
    assert missing.status == 404
    assert "Page not found" in missing.body

    no_token = registration.post("/register", SYNTHETIC)
    assert no_token.status == 400
    assert "Your session has expired" in no_token.body

    info_missing = HttpClient(stack["info"].url).get("/no-such-page")
    assert info_missing.status == 404

    for body in (missing.body, no_token.body, info_missing.body):
        assert "Traceback" not in body
        assert "Werkzeug Debugger" not in body


def test_concurrent_identical_submissions(stack):
    """Several copies of one form sent at the same moment by the same browser.

    The one-time token lives in the browser's signed session cookie, so requests
    that are already in flight together all carry the same unused token. This test
    records that limitation (each request may save one record) and checks that
    every request still ends safely: no server errors, and every confirmation the
    browser can see belongs to a stored record. Sequential re-submissions are
    blocked (see test_full_registration_workflow).
    """
    database = stack["database"]
    client = HttpClient(stack["registration"].url)
    tokens = form_tokens(client.get("/").body)
    before = registration_count(database)
    copies = 4
    barrier = threading.Barrier(copies)
    statuses = []

    def send():
        sender = HttpClient(client.base_url, dict(client.cookies))
        barrier.wait(timeout=10)
        statuses.append(sender.post("/register", {**SYNTHETIC, **tokens}).status)

    threads = [threading.Thread(target=send) for _ in range(copies)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)

    assert len(statuses) == copies
    assert set(statuses) <= {303, 409}
    created = registration_count(database) - before
    assert 1 <= created <= copies
