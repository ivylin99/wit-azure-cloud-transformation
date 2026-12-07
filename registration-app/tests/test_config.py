import importlib

import pytest
from sqlalchemy import inspect

import app as app_module
import config
import database
from app import create_app
from config import get_config


@pytest.fixture
def reload_config(monkeypatch):
    """Re-import config.py with a modified environment, then restore it afterwards.

    Config classes read environment variables when the module is imported, so a
    real environment test has to reload the module rather than patch attributes.
    """

    def _reload(**env):
        for name, value in env.items():
            if value is None:
                monkeypatch.delenv(name, raising=False)
            else:
                monkeypatch.setenv(name, value)
        importlib.reload(config)

    yield _reload
    monkeypatch.undo()
    importlib.reload(config)


def test_module_level_app_uses_testing_config():
    # The root conftest sets APP_ENV=testing before app.py is imported, so the
    # gunicorn entry point never touches instance/registrations.db during tests.
    assert app_module.app.config["TESTING"] is True
    assert app_module.app.config["DATABASE_URL"] == "sqlite:///:memory:"


def test_testing_config_uses_in_memory_sqlite():
    assert get_config("testing").DATABASE_URL == "sqlite:///:memory:"


def test_unknown_environment_is_rejected():
    with pytest.raises(ValueError):
        get_config("staging")


def test_production_requires_secret_key():
    with pytest.raises(RuntimeError, match="SECRET_KEY"):
        create_app("production", {"SECRET_KEY": None, "DATABASE_URL": "sqlite://"})


def test_production_requires_database_url():
    with pytest.raises(RuntimeError, match="DATABASE_URL"):
        create_app("production", {"SECRET_KEY": "x" * 32, "DATABASE_URL": None})


def test_production_rejects_short_secret_key():
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        create_app("production", {"SECRET_KEY": "too-short", "DATABASE_URL": "sqlite://"})


def test_development_never_uses_a_secret_from_the_code(reload_config):
    # Regression: development used a fixed fallback key, which would let anyone
    # forge session cookies if the app were deployed without APP_ENV=production.
    reload_config(SECRET_KEY=None)
    first = config.DevelopmentConfig.SECRET_KEY
    reload_config(SECRET_KEY=None)
    second = config.DevelopmentConfig.SECRET_KEY
    assert len(first) == 64
    assert first != second


def test_development_uses_secret_key_from_environment(reload_config):
    reload_config(SECRET_KEY="a-local-secret-from-the-environment")
    assert config.DevelopmentConfig.SECRET_KEY == "a-local-secret-from-the-environment"


def test_production_does_not_create_tables(tmp_path):
    # Regression: production ran CREATE TABLE at startup. On Azure SQL the schema
    # is applied by script and the app identity has data permissions only.
    app = create_app(
        "production",
        {"SECRET_KEY": "x" * 32, "DATABASE_URL": f"sqlite:///{tmp_path / 'prod.db'}"},
    )
    with app.app_context():
        assert inspect(database.get_engine()).get_table_names() == []


def test_development_creates_tables(tmp_path):
    app = create_app("development", {"DATABASE_URL": f"sqlite:///{tmp_path / 'dev.db'}"})
    with app.app_context():
        assert inspect(database.get_engine()).get_table_names() == ["registrations"]


@pytest.mark.parametrize("environment", ["development", "production"])
def test_flask_debug_variable_does_not_enable_debug_mode(monkeypatch, tmp_path, environment):
    # Regression: Flask reads FLASK_DEBUG when the app is created, so a stray
    # FLASK_DEBUG=1 app setting would have enabled debug mode under gunicorn.
    monkeypatch.setenv("FLASK_DEBUG", "1")
    app = create_app(
        environment,
        {"SECRET_KEY": "x" * 32, "DATABASE_URL": f"sqlite:///{tmp_path / 'd.db'}"},
    )
    assert app.debug is False
    assert app.config["PROPAGATE_EXCEPTIONS"] is None


def test_production_uses_secure_cookies():
    app = create_app("production", {"SECRET_KEY": "x" * 32, "DATABASE_URL": "sqlite://"})
    assert app.config["SESSION_COOKIE_SECURE"] is True
    assert app.config["SESSION_COOKIE_HTTPONLY"] is True
    assert app.config["SESSION_COOKIE_SAMESITE"] == "Lax"
    assert app.debug is False


def test_default_information_url_is_local(client):
    html = client.get("/").get_data(as_text=True)
    assert 'href="http://127.0.0.1:5050"' in html


def test_information_url_from_config(tmp_path):
    url = "https://information.example.test"
    app = create_app(
        "testing",
        {"INFORMATION_APP_URL": url + "/", "DATABASE_URL": f"sqlite:///{tmp_path / 't.db'}"},
    )
    html = app.test_client().get("/").get_data(as_text=True)
    assert f'href="{url}"' in html
    assert f'href="{url}/#campuses"' in html
    assert "127.0.0.1:5050" not in html


def test_information_url_from_environment(reload_config, tmp_path):
    reload_config(INFORMATION_APP_URL="https://env.example.test/")
    app = create_app("testing", {"DATABASE_URL": f"sqlite:///{tmp_path / 't.db'}"})
    assert app.config["INFORMATION_APP_URL"] == "https://env.example.test"
    html = app.test_client().get("/").get_data(as_text=True)
    assert 'href="https://env.example.test"' in html


@pytest.mark.parametrize(
    "bad_url", ["javascript:alert(1)", "information.example.test", "ftp://example.test", ""]
)
def test_invalid_information_url_is_rejected(bad_url, tmp_path):
    with pytest.raises(ValueError, match="INFORMATION_APP_URL"):
        create_app(
            "testing",
            {"INFORMATION_APP_URL": bad_url, "DATABASE_URL": f"sqlite:///{tmp_path / 't.db'}"},
        )


def test_outdated_local_table_fails_early_with_instructions(tmp_path):
    # A development database from before submission_key: stop at startup with a
    # clear instruction instead of failing on the first registration. Read-only.
    import sqlite3

    path = tmp_path / "old.db"
    connection = sqlite3.connect(path)
    connection.execute("CREATE TABLE registrations (id INTEGER PRIMARY KEY, reference TEXT)")
    connection.close()
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match="migrate_sqlite_submission_key"):
        create_app("development", {"DATABASE_URL": f"sqlite:///{path}"})
    assert path.read_bytes() == before


def test_migrated_local_database_works(tmp_path):
    path = tmp_path / "current.db"
    create_app("development", {"DATABASE_URL": f"sqlite:///{path}"})
    # A second start on the same file passes the schema check.
    app = create_app("development", {"DATABASE_URL": f"sqlite:///{path}"})
    assert app.test_client().get("/health/ready").status_code == 200
