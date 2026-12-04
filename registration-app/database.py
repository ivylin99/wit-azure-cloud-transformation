"""Database engine and session setup (SQLAlchemy 2).

The rest of the app only uses get_session_factory() and check_connection(); the
database URL is the single configuration boundary between local SQLite and Azure
SQL Database.

Azure SQL is reached through SQLAlchemy's SQL Server dialect, pyodbc and the
Microsoft ODBC Driver 18 for SQL Server. azure_sql_url() builds the connection
from two non-secret settings (server host name and database name). It contains
no password: the ODBC driver signs in with the web app's system-assigned managed
identity (Authentication=ActiveDirectoryMsi), the connection is encrypted and
the server certificate is validated (Encrypt=yes, TrustServerCertificate=no).
"""

import os
import re

from flask import Flask, current_app
from sqlalchemy import URL, create_engine, event, inspect, make_url, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from models import Base

EXTENSION_KEY = "wit_db"

ODBC_DRIVER = "ODBC Driver 18 for SQL Server"
# Seconds to wait for a sign-in to Azure SQL (ODBC "Connection Timeout").
LOGIN_TIMEOUT = 30
# Seconds a single statement may run before the driver cancels it (pyodbc).
QUERY_TIMEOUT = 30
# Seconds SQLite waits for another writer to finish before reporting "locked".
SQLITE_BUSY_TIMEOUT = 10
# Replace pooled Azure SQL connections after 30 minutes: idle connections can be
# closed by the Azure SQL gateway (pre-ping also replaces any that were).
POOL_RECYCLE = 1800
POOL_TIMEOUT = 10  # seconds to wait for a free pooled connection

# Only an Azure SQL logical server host name, e.g. sql-example.database.windows.net.
# The strict patterns also keep ';', '{' and '}' out of the ODBC connection string.
AZURE_SQL_HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.database\.windows\.net")
AZURE_SQL_DATABASE_NAME = re.compile(r"[A-Za-z0-9_-]{1,128}")


SQLSTATE = re.compile(r"[0-9A-Z]{5}")


def describe_error(exc: BaseException) -> str:
    """Safe log text for a database error: its type and, if any, the ODBC SQLSTATE.

    The SQLSTATE (e.g. 28000 login failed, HYT00 timeout, 01000/IM002 driver not
    found) is enough to diagnose a connection problem. The full message is never
    logged: SQLAlchemy includes SQL parameters (form data) in it.
    """
    original = getattr(exc, "orig", None)
    args = getattr(original, "args", ())
    code = args[0] if args and isinstance(args[0], str) and SQLSTATE.fullmatch(args[0]) else None
    return f"{type(exc).__name__}, SQLSTATE {code}" if code else type(exc).__name__


def running_on_app_service() -> bool:
    """True inside Azure App Service, which sets WEBSITE_SITE_NAME for every app."""
    return bool(os.environ.get("WEBSITE_SITE_NAME"))


def azure_sql_url(server: str, database: str) -> URL:
    """SQLAlchemy URL for Azure SQL with managed identity (no credentials inside)."""
    server = (server or "").strip().lower()
    if not AZURE_SQL_HOST.fullmatch(server):
        raise ValueError(
            "AZURE_SQL_SERVER must be the server's host name, "
            "for example <server-name>.database.windows.net"
        )
    if not AZURE_SQL_DATABASE_NAME.fullmatch(database or ""):
        raise ValueError("AZURE_SQL_DATABASE must be a database name (letters, digits, - and _)")
    odbc = ";".join(
        (
            f"Driver={{{ODBC_DRIVER}}}",
            f"Server=tcp:{server},1433",
            f"Database={database}",
            "Encrypt=yes",
            "TrustServerCertificate=no",
            f"Connection Timeout={LOGIN_TIMEOUT}",
            "Authentication=ActiveDirectoryMsi",
        )
    )
    return URL.create("mssql+pyodbc", query={"odbc_connect": odbc})


def is_sqlite(database_url: str | URL) -> bool:
    return make_url(database_url).get_backend_name() == "sqlite"


def build_engine(database_url: str | URL, **options) -> Engine:
    """Create the engine. `options` go to create_engine (tests pass a stand-in `module`)."""
    url = make_url(database_url)
    if url.get_backend_name() == "sqlite":
        kwargs = {"connect_args": {"check_same_thread": False, "timeout": SQLITE_BUSY_TIMEOUT}}
        if url.database in {None, "", ":memory:"}:
            # One shared connection, otherwise each connection gets its own empty DB.
            kwargs["poolclass"] = StaticPool
        return create_engine(url, **kwargs, **options)

    engine = create_engine(
        url,
        pool_pre_ping=True,
        pool_recycle=POOL_RECYCLE,
        pool_timeout=POOL_TIMEOUT,
        **options,
    )
    if url.get_driver_name() == "pyodbc":

        @event.listens_for(engine, "connect")
        def set_query_timeout(dbapi_connection, _record):
            dbapi_connection.timeout = QUERY_TIMEOUT

    return engine


def init_app(app: Flask) -> None:
    engine = build_engine(app.config["DATABASE_URL"])
    # Local convenience: create missing tables. Off in production, where the
    # Azure SQL schema is applied with database/azure-sql-schema.sql instead.
    if app.config["AUTO_CREATE_TABLES"]:
        Base.metadata.create_all(engine)
        check_local_schema(engine)
    app.extensions[EXTENSION_KEY] = {
        "engine": engine,
        "session_factory": sessionmaker(bind=engine, expire_on_commit=False),
    }


def check_local_schema(engine: Engine) -> None:
    """Fail early when an existing local table is older than the model (read-only check).

    create_all() adds missing tables but never changes an existing one, so a local
    database created before a new column would only fail later, on the first save.
    """
    inspector = inspect(engine)
    for table in Base.metadata.sorted_tables:
        found = {column["name"] for column in inspector.get_columns(table.name)}
        missing = sorted(set(table.columns.keys()) - found)
        if missing:
            raise RuntimeError(
                f"The local '{table.name}' table has no column(s) {', '.join(missing)}. "
                "Migrate it (scripts/migrate_sqlite_submission_key.py, which makes a backup "
                "first) or start with a new database file."
            )


def get_session_factory() -> sessionmaker:
    return current_app.extensions[EXTENSION_KEY]["session_factory"]


def get_engine() -> Engine:
    return current_app.extensions[EXTENSION_KEY]["engine"]


def check_connection() -> None:
    """Run SELECT 1 on a pooled connection; raises SQLAlchemyError when it fails.

    This proves only that the database accepts a connection and a query. It does
    not check the schema, the app's table permissions or any data. The connection
    goes back to the pool when the block ends, also after an error.
    """
    with get_engine().connect() as connection:
        connection.execute(text("SELECT 1")).scalar_one()
