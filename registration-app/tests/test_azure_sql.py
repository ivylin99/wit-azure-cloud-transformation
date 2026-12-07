"""Azure SQL connection settings, checked without Azure and without an ODBC driver.

A stand-in for the pyodbc module receives exactly what pyodbc would receive. Live
connectivity (driver installed, managed identity, firewall, permissions) can only be
verified inside Azure App Service, with /health/ready and a real registration.
"""

import logging

import pytest
from sqlalchemy import make_url

import database
from app import create_app

SERVER = "sql-example-01.database.windows.net"
AZURE = {"SECRET_KEY": "x" * 32, "AZURE_SQL_SERVER": SERVER, "AZURE_SQL_DATABASE": "sqldb-example"}


class StandInPyodbc:
    """Just enough of the pyodbc module for SQLAlchemy; every connection attempt fails."""

    paramstyle = "qmark"
    version = "5.5.0"
    attempts: list[str] = []

    class Cursor:
        def nextset(self):
            return False

    class Error(Exception):
        pass

    class ProgrammingError(Error):
        pass

    class OperationalError(Error):
        pass

    class InterfaceError(Error):
        pass

    @classmethod
    def connect(cls, *args, **kwargs):
        cls.attempts.append(args[0] if args else kwargs)
        raise cls.OperationalError("HYT00", "[HYT00] Login timeout expired (stand-in driver)")


@pytest.fixture
def stand_in_driver(monkeypatch):
    StandInPyodbc.attempts = []
    real_build_engine = database.build_engine

    def build_engine(url, **options):
        return real_build_engine(url, module=StandInPyodbc, **options)

    monkeypatch.setattr(database, "build_engine", build_engine)
    return StandInPyodbc


def odbc_settings(url) -> dict[str, str]:
    odbc = make_url(url).query["odbc_connect"]
    return dict(part.split("=", 1) for part in odbc.split(";"))


def test_connection_uses_managed_identity_and_validated_encryption():
    settings = odbc_settings(database.azure_sql_url(SERVER, "sqldb-example"))
    assert settings == {
        "Driver": "{ODBC Driver 18 for SQL Server}",
        "Server": f"tcp:{SERVER},1433",
        "Database": "sqldb-example",
        "Encrypt": "yes",
        "TrustServerCertificate": "no",
        "Connection Timeout": "30",
        "Authentication": "ActiveDirectoryMsi",
    }


def test_connection_contains_no_credentials():
    url = database.azure_sql_url(SERVER, "sqldb-example")
    assert url.username is None and url.password is None
    odbc = url.query["odbc_connect"].lower()
    for secret in ("uid=", "pwd=", "password", "accesstoken"):
        assert secret not in odbc


def test_server_name_is_normalised():
    settings = odbc_settings(database.azure_sql_url(" SQL-Example-01.Database.Windows.Net ", "db"))
    assert settings["Server"] == f"tcp:{SERVER},1433"


@pytest.mark.parametrize(
    "server",
    [
        "",
        "sql-example-01",  # short name: the full host name is required
        "sql.example.com",  # not an Azure SQL server
        "-bad.database.windows.net",
        f"{SERVER};TrustServerCertificate=yes",  # attempt to weaken the connection
        f"{SERVER},1434",
        "evil.database.windows.net.example.com",
    ],
)
def test_unexpected_server_names_are_rejected(server):
    with pytest.raises(ValueError, match="AZURE_SQL_SERVER"):
        database.azure_sql_url(server, "sqldb-example")


@pytest.mark.parametrize("name", ["", "db;Encrypt=no", "db}", "a" * 129, "db name"])
def test_unexpected_database_names_are_rejected(name):
    with pytest.raises(ValueError, match="AZURE_SQL_DATABASE"):
        database.azure_sql_url(SERVER, name)


def test_production_app_connects_through_the_odbc_driver(stand_in_driver, caplog):
    app = create_app("production", AZURE)
    url = app.config["DATABASE_URL"]
    assert url.drivername == "mssql+pyodbc"

    with caplog.at_level(logging.WARNING):
        response = app.test_client().get("/health/ready")
    # The stand-in driver refuses every login: readiness reports it without details.
    assert response.status_code == 503
    assert response.get_json() == {"status": "unavailable"}
    body = response.get_data(as_text=True)
    assert SERVER not in body and "Driver" not in body
    # The driver received the managed-identity connection string unchanged.
    assert stand_in_driver.attempts
    assert "Authentication=ActiveDirectoryMsi" in stand_in_driver.attempts[0]
    assert "Encrypt=yes" in stand_in_driver.attempts[0]
    # Logs name the error type only, never the server or the connection string.
    assert "Readiness check failed (OperationalError, SQLSTATE HYT00)." in caplog.text
    assert "Login timeout expired" not in caplog.text
    assert SERVER not in caplog.text and "odbc_connect" not in caplog.text


def test_production_app_never_creates_tables_on_azure_sql(stand_in_driver):
    create_app("production", AZURE)
    assert stand_in_driver.attempts == []  # no connection (and no DDL) at startup


def test_pooled_connections_get_a_query_timeout_and_are_recycled():
    engine = database.build_engine(database.azure_sql_url(SERVER, "db"), module=StandInPyodbc)

    class Connection:
        timeout = 0

    connection = Connection()
    [set_query_timeout] = [
        listener
        for listener in engine.pool.dispatch.connect
        if getattr(listener, "__name__", "") == "set_query_timeout"
    ]
    set_query_timeout(connection, None)
    assert connection.timeout == database.QUERY_TIMEOUT
    assert engine.pool._recycle == database.POOL_RECYCLE
    assert engine.pool._pre_ping is True


@pytest.mark.parametrize(
    ("settings", "message"),
    [
        ({"AZURE_SQL_SERVER": SERVER}, "must both be set"),
        ({"AZURE_SQL_DATABASE": "db"}, "must both be set"),
        (
            {"AZURE_SQL_SERVER": SERVER, "AZURE_SQL_DATABASE": "db", "DATABASE_URL": "sqlite://"},
            "not both",
        ),
        ({}, "No database configured"),
    ],
)
def test_incomplete_or_conflicting_database_settings_fail_at_startup(settings, message):
    overrides = {"SECRET_KEY": "x" * 32, "DATABASE_URL": None} | settings
    with pytest.raises(RuntimeError, match=message):
        create_app("production", overrides)


def test_sqlite_is_refused_on_app_service(monkeypatch, tmp_path):
    monkeypatch.setenv("WEBSITE_SITE_NAME", "app-example")
    with pytest.raises(RuntimeError, match="SQLite is not supported on Azure App Service"):
        create_app(
            "production",
            {
                "SECRET_KEY": "x" * 32,
                "DATABASE_URL": f"sqlite:///{tmp_path / 'r.db'}",
                "INFORMATION_APP_URL": "https://information.example.test",
            },
        )
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("url", [None, "", "http://information.example.test"])
def test_app_service_requires_an_https_information_url(monkeypatch, stand_in_driver, url):
    monkeypatch.setenv("WEBSITE_SITE_NAME", "app-example")
    with pytest.raises(RuntimeError, match="INFORMATION_APP_URL"):
        create_app("production", AZURE | {"INFORMATION_APP_URL": url})


def test_app_service_with_azure_sql_settings_starts(monkeypatch, stand_in_driver):
    monkeypatch.setenv("WEBSITE_SITE_NAME", "app-example")
    url = "https://information.example.test"
    app = create_app("production", AZURE | {"INFORMATION_APP_URL": url})
    assert app.config["INFORMATION_APP_URL"] == url
    assert app.test_client().get("/health").status_code == 200
