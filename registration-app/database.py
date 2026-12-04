"""Database engine and session setup (SQLAlchemy 2.0).

The rest of the app only uses get_session_factory(); the database URL is the
single configuration boundary between local SQLite and the future Azure SQL
connection (Phases 5 and 8), which will change the URL, not this code's callers.
"""

from flask import Flask, current_app
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from models import Base

EXTENSION_KEY = "wit_db"


def build_engine(database_url: str) -> Engine:
    if database_url.startswith("sqlite"):
        kwargs = {"connect_args": {"check_same_thread": False}}
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            # One shared connection, otherwise each connection gets its own empty DB.
            kwargs["poolclass"] = StaticPool
        return create_engine(database_url, **kwargs)
    return create_engine(database_url, pool_pre_ping=True)


def init_app(app: Flask) -> None:
    engine = build_engine(app.config["DATABASE_URL"])
    # Local convenience: create missing tables. Off in production, where the
    # Azure SQL schema is applied with database/azure-sql-schema.sql instead.
    if app.config["AUTO_CREATE_TABLES"]:
        Base.metadata.create_all(engine)
    app.extensions[EXTENSION_KEY] = {
        "engine": engine,
        "session_factory": sessionmaker(bind=engine, expire_on_commit=False),
    }


def get_session_factory() -> sessionmaker:
    return current_app.extensions[EXTENSION_KEY]["session_factory"]


def get_engine() -> Engine:
    return current_app.extensions[EXTENSION_KEY]["engine"]
