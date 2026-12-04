"""Environment-specific configuration.

Every value comes from environment variables: there are no credentials in code.
Local development uses SQLite. Azure uses Azure SQL Database through a managed
identity connection string set as an App Service application setting.
"""

import os
import secrets


class BaseConfig:
    SECRET_KEY = os.environ.get("SECRET_KEY")
    DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///instance/registrations.db")
    TESTING = False


class DevelopmentConfig(BaseConfig):
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-not-secret")


class TestingConfig(BaseConfig):
    TESTING = True
    SECRET_KEY = secrets.token_hex(32)
    DATABASE_URL = "sqlite:///:memory:"


class ProductionConfig(BaseConfig):
    """SECRET_KEY and DATABASE_URL must be supplied by App Service settings."""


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
