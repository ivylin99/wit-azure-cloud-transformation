"""Environment-specific configuration.

Every value comes from environment variables: there are no credentials in code.
Local development and the automated tests use SQLite. On Azure, the app uses
Azure SQL Database: AZURE_SQL_SERVER and AZURE_SQL_DATABASE (App Service
application settings) name the database, and the web app's managed identity
signs in, so no database password exists anywhere (see database.azure_sql_url).
"""

import os
import secrets
from datetime import timedelta


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    # Database, resolved in create_app():
    #   AZURE_SQL_SERVER + AZURE_SQL_DATABASE  Azure SQL with managed identity
    #   DATABASE_URL                           any SQLAlchemy URL (local SQLite, tests)
    #   neither                                SQLite in instance/ (not in production)
    DATABASE_URL = os.environ.get("DATABASE_URL")
    AZURE_SQL_SERVER = os.environ.get("AZURE_SQL_SERVER")
    AZURE_SQL_DATABASE = os.environ.get("AZURE_SQL_DATABASE")
    # Public URL of the informational website. Defaults to the local app, except on
    # Azure App Service, where it must be set (resolved in create_app()).
    INFORMATION_APP_URL = os.environ.get("INFORMATION_APP_URL")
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
    """SECRET_KEY and the database settings must be supplied by App Service settings."""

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
