"""scripts/inspect_sqlite.py: read-only, no personal data, no file creation."""

import hashlib
import sqlite3
from pathlib import Path

import pytest

import inspect_sqlite

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = (ROOT / "database" / "sqlite-schema.sql").read_text()


@pytest.fixture
def database(tmp_path) -> Path:
    path = tmp_path / "registrations.db"
    with sqlite3.connect(path) as connection:
        connection.executescript(SCHEMA)
        connection.executemany(
            "INSERT INTO registrations (reference, submission_key, first_name, last_name, email,"
            " campus, school, program, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    "WIT-AAAAAAA2",
                    "a" * 64,
                    "Robin",
                    "Sample",
                    "robin.sample@example.com",
                    "calgary",
                    "it",
                    "networking",
                    "2026-12-01 10:00:00",
                ),
                (
                    "WIT-BBBBBBB3",
                    "b" * 64,
                    "Kai",
                    "Example",
                    "kai.example@example.com",
                    "edmonton",
                    "business",
                    "marketing",
                    "2026-12-02 11:00:00",
                ),
            ],
        )
    connection.close()
    return path


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_report_lists_tables_schema_and_count(database):
    output = inspect_sqlite.report(database)
    assert "Mode: read-only" in output
    assert "Tables: registrations" in output
    assert "reference" in output and "UNIQUE" in output
    assert "Registrations: 2" in output
    assert "WIT-" not in output  # references only on request


def test_recent_references_are_newest_first_without_personal_data(database):
    output = inspect_sqlite.report(database, recent=5)
    assert output.index("WIT-BBBBBBB3") < output.index("WIT-AAAAAAA2")
    for personal in ("Robin", "Kai", "Sample", "robin.sample", "@example.com"):
        assert personal not in output


def test_database_is_not_modified(database):
    before = digest(database)
    inspect_sqlite.report(database, recent=2)
    assert digest(database) == before


def test_connection_refuses_writes(database):
    connection = inspect_sqlite.connect_read_only(database)
    try:
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("DELETE FROM registrations")
    finally:
        connection.close()


def test_missing_database_is_reported_and_not_created(tmp_path, capsys):
    missing = tmp_path / "missing.db"
    assert inspect_sqlite.main(["--db", str(missing)]) == 1
    assert "Database not found" in capsys.readouterr().err
    assert not missing.exists()


def test_database_without_registrations_table(tmp_path):
    empty = tmp_path / "empty.db"
    sqlite3.connect(empty).close()
    output = inspect_sqlite.report(empty)
    assert "Tables: (none)" in output
    assert "does not exist" in output


@pytest.mark.parametrize("value", ["-1", "101"])
def test_recent_limit_is_validated(value):
    with pytest.raises(SystemExit):
        inspect_sqlite.parse_args(["--recent", value])


def test_default_path_is_the_local_registration_database():
    expected = ROOT / "registration-app" / "instance" / "registrations.db"
    assert inspect_sqlite.parse_args([]).db == expected
