"""Production configuration under gunicorn: fail safely, never fall back silently."""

import secrets

import pytest

from harness import (
    HttpClient,
    form_tokens,
    gunicorn_env,
    query,
    running,
    start_gunicorn,
    wait_for_exit,
)
from harness import free_port as port

VALID_FORM = {
    "first_name": "Config",
    "last_name": "Checker",
    "email": "config.checker@example.com",
    "campus": "calgary",
    "school": "it",
    "program": "networking",
    "confirm": "yes",
}


def production_env(tmp_path, **overrides):
    settings = {
        "APP_ENV": "production",
        "SECRET_KEY": secrets.token_hex(32),
        "DATABASE_URL": f"sqlite:///{tmp_path / 'registrations.db'}",
        "INFORMATION_APP_URL": "https://information.example.test",
    }
    settings.update(overrides)
    return gunicorn_env(**settings)


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"SECRET_KEY": None}, "SECRET_KEY must be set"),
        ({"SECRET_KEY": "short-secret"}, "SECRET_KEY must be at least 32 characters"),
        ({"DATABASE_URL": None}, "No database configured"),
        ({"INFORMATION_APP_URL": "javascript:alert(1)"}, "INFORMATION_APP_URL must be"),
    ],
    ids=["missing-secret", "short-secret", "missing-database", "unsafe-url"],
)
def test_registration_production_refuses_unsafe_configuration(
    packages, tmp_path, overrides, message
):
    package = packages["registration-app"]
    server = start_gunicorn(
        package, port(), production_env(tmp_path, **overrides), tmp_path / "gunicorn.log"
    )
    assert wait_for_exit(server) != 0
    assert message in server.log
    # No silent fallback to a local SQLite database
    assert not (package / "instance").exists()
    assert not list(package.rglob("*.db"))


def test_information_app_refuses_unsafe_registration_url(packages, tmp_path):
    env = gunicorn_env(REGISTRATION_APP_URL="javascript:alert(1)")
    server = start_gunicorn(packages["information-app"], port(), env, tmp_path / "gunicorn.log")
    assert wait_for_exit(server) != 0
    assert "REGISTRATION_APP_URL must be an absolute http(s) URL" in server.log


def test_production_does_not_create_tables_and_fails_safely(packages, tmp_path):
    """Without the schema script, saving fails with a generic message; no tables appear."""
    database = tmp_path / "registrations.db"
    database.touch()  # an empty database: the schema script has not been applied
    env = production_env(tmp_path, DATABASE_URL=f"sqlite:///{database}")
    with running(packages["registration-app"], env, tmp_path / "gunicorn.log") as server:
        client = HttpClient(server.url)
        page = client.get("/")
        assert page.status == 200
        tokens = form_tokens(page.body)

        response = client.post("/register", {**VALID_FORM, **tokens})
        assert response.status == 503
        assert "We could not save your registration. Nothing was submitted." in response.body
        for leak in ("OperationalError", "no such table", "Traceback", str(database)):
            assert leak not in response.body

        assert query(database, "SELECT name FROM sqlite_master WHERE type = 'table'") == []
        assert "Registration could not be saved (OperationalError)." in server.log
        assert "config.checker" not in server.log


def test_flask_debug_variable_is_ignored_under_gunicorn(packages, tmp_path):
    env = production_env(tmp_path, FLASK_DEBUG="1")
    with running(packages["registration-app"], env, tmp_path / "gunicorn.log") as server:
        response = HttpClient(server.url).get("/no-such-page")
        assert response.status == 404
        assert "Werkzeug Debugger" not in response.body
        assert "Page not found" in response.body


def test_readiness_reports_an_unreachable_database(packages, tmp_path):
    # The app starts (liveness 200) but the database cannot be opened: readiness 503,
    # with no details in the response and only the error type in the log.
    missing = tmp_path / "no-such-folder" / "registrations.db"
    env = production_env(tmp_path, DATABASE_URL=f"sqlite:///{missing}")
    with running(packages["registration-app"], env, tmp_path / "gunicorn.log") as server:
        client = HttpClient(server.url)
        assert client.get("/health").status == 200
        ready = client.get("/health/ready")
        assert ready.status == 503
        assert ready.body.strip() == '{"status":"unavailable"}'
        assert "Readiness check failed (OperationalError)." in server.log
        assert str(missing) not in server.log and str(missing) not in ready.body


def test_sqlite_is_refused_when_running_on_app_service(packages, tmp_path):
    # WEBSITE_SITE_NAME is set by App Service: there the app must use Azure SQL.
    env = production_env(
        tmp_path, WEBSITE_SITE_NAME="app-example", INFORMATION_APP_URL="https://info.example.test"
    )
    server = start_gunicorn(packages["registration-app"], port(), env, tmp_path / "gunicorn.log")
    assert wait_for_exit(server) != 0
    assert "SQLite is not supported on Azure App Service" in server.log
    assert not list(packages["registration-app"].rglob("*.db"))


def test_information_app_requires_https_registration_url_on_app_service(packages, tmp_path):
    env = gunicorn_env(WEBSITE_SITE_NAME="app-example", REGISTRATION_APP_URL=None)
    server = start_gunicorn(packages["information-app"], port(), env, tmp_path / "gunicorn.log")
    assert wait_for_exit(server) != 0
    assert "REGISTRATION_APP_URL must be set to an https:// URL on Azure" in server.log


@pytest.mark.parametrize("app", ["information-app", "registration-app"])
def test_graceful_shutdown(packages, tmp_path, app):
    database = tmp_path / "registrations.db"
    database.touch()
    env = (
        production_env(tmp_path, DATABASE_URL=f"sqlite:///{database}")
        if app == "registration-app"
        else gunicorn_env()
    )
    with running(packages[app], env, tmp_path / "gunicorn.log", workers=2) as server:
        assert HttpClient(server.url).get("/health").status == 200
    # running() sent SIGTERM on exit; gunicorn finishes its workers and exits cleanly
    assert server.process.returncode == 0
    assert "Shutting down: Master" in server.log
