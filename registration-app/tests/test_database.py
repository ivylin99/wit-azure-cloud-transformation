"""Database model and schema checks that need no live database server.

Azure SQL compatibility is only checked here at the DDL level (SQLAlchemy's
SQL Server dialect). It has not been verified against a live Azure SQL database.
"""

import re
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy.dialects import mssql, sqlite
from sqlalchemy.schema import CreateTable

from models import Registration

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "database"
TEXT_COLUMNS = {
    "reference": 20,
    "first_name": 100,
    "last_name": 100,
    "email": 254,
    "campus": 50,
    "school": 50,
    "program": 100,
}


def ddl(dialect) -> str:
    return str(CreateTable(Registration.__table__).compile(dialect=dialect))


def test_sql_server_ddl_uses_unicode_text_columns():
    # Regression: String columns compile to VARCHAR on SQL Server, which cannot
    # store every Unicode name. Unicode columns compile to NVARCHAR.
    statement = ddl(mssql.dialect())
    for column, length in TEXT_COLUMNS.items():
        assert f"{column} NVARCHAR({length}) NOT NULL" in statement
    assert "created_at DATETIMEOFFSET NOT NULL" in statement
    assert "UNIQUE (reference)" in statement


def test_azure_sql_script_matches_the_model():
    script = (SCHEMA_DIR / "azure-sql-schema.sql").read_text()
    for column, length in TEXT_COLUMNS.items():
        assert re.search(rf"\b{column}\s+NVARCHAR\({length}\)\s+NOT NULL", script), column
    assert re.search(r"\bcreated_at\s+DATETIMEOFFSET\s+NOT NULL", script)
    assert "CONSTRAINT UQ_registrations_reference UNIQUE" in script


def test_sqlite_script_matches_the_model():
    script = (SCHEMA_DIR / "sqlite-schema.sql").read_text()
    sqlite_ddl = ddl(sqlite.dialect())
    for column, length in TEXT_COLUMNS.items():
        assert f"{column} VARCHAR({length}) NOT NULL" in sqlite_ddl
        assert re.search(rf"\b{column}\s+VARCHAR\({length}\)\s+NOT NULL", script), column
    assert re.search(r"\breference\s+VARCHAR\(20\)\s+NOT NULL UNIQUE", script)


def test_unicode_names_round_trip_through_sqlite(submit, registrations):
    submit(first_name="Zoë", last_name="Ngô-Łukasiewicz")
    record = registrations.all()[0]
    assert (record.first_name, record.last_name) == ("Zoë", "Ngô-Łukasiewicz")


def test_created_at_is_recent_utc(submit, registrations):
    before = datetime.now(UTC).replace(tzinfo=None)
    submit()
    created = registrations.all()[0].created_at
    # SQLite returns naive datetimes; the value written was UTC.
    created = created.replace(tzinfo=None)
    assert before <= created <= datetime.now(UTC).replace(tzinfo=None)
