"""Environment-specific configuration.

Every value comes from environment variables: there are no credentials in code.
Local development uses SQLite in the app's instance/ folder (git-ignored).
Azure will use Azure SQL Database through a managed-identity connection string
set as an App Service application setting (Phases 5 and 8).
"""

import os
import secrets
from datetime import timedelta


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    # None means "use SQLite in the instance folder" (resolved in create_app).
    DATABASE_URL = os.environ.get("DATABASE_URL")
    INFORMATION_APP_URL = os.environ.get("INFORMATION_APP_URL", "http://127.0.0.1:5050")
    TESTING = False
    # Flask turns debug mode on when FLASK_DEBUG=1 is set, even under gunicorn.
    # Force it off; `flask run` re-applies FLASK_DEBUG for local development only.
    DEBUG = False
    CSRF_ENABLED = True
    # Create missing tables at startup (local SQLite convenience only).
    AUTO_CREATE_TABLES = True

    # Session cookie: holds only the CSRF token and the last registration reference.
    SESSION_COOKIE_NAME = "wit_registration_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False

    # Reject unexpectedly large form posts (the form is a few hundred bytes).
    MAX_CONTENT_LENGTH = 16 * 1024

    # How long the confirmation page stays available to the submitting browser.
    CONFIRMATION_LIFETIME = timedelta(minutes=30)


class DevelopmentConfig(BaseConfig):
    # No secret is kept in code. Without SECRET_KEY, a random key is generated for
    # each server process, so form tokens reset when the local server restarts.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = secrets.token_hex(32)
    DATABASE_URL = "sqlite:///:memory:"


class ProductionConfig(BaseConfig):
    """SECRET_KEY and DATABASE_URL must be supplied by App Service settings."""

    SESSION_COOKIE_SECURE = True
    # The Azure SQL schema is applied with database/azure-sql-schema.sql. The app's
    # managed identity gets data permissions only, so the app never runs DDL there.
    AUTO_CREATE_TABLES = False


CONFIGS = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def get_config(name: str | None = None) -> type[BaseConfig]:
    name = name or os.environ.get("APP_ENV", "development")
    try:
        return CONFIGS[name]
    except KeyError:
        raise ValueError(f"Unknown APP_ENV: {name!r}") from None
