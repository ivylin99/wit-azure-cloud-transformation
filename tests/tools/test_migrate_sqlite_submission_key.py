"""scripts/migrate_sqlite_submission_key.py, run only against temporary databases."""

import hashlib
import sqlite3
from pathlib import Path

import pytest

import migrate_sqlite_submission_key as migration

ROOT = Path(__file__).resolve().parents[2]
CURRENT_SCHEMA = (ROOT / "database" / "sqlite-schema.sql").read_text()
# The schema of development databases created by an earlier schema version (no submission_key).
LEGACY_SCHEMA = """
CREATE TABLE registrations (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reference   VARCHAR(20)  NOT NULL UNIQUE,
    first_name  VARCHAR(100) NOT NULL,
    last_name   VARCHAR(100) NOT NULL,
    email       VARCHAR(254) NOT NULL,
    campus      VARCHAR(50)  NOT NULL,
    school      VARCHAR(50)  NOT NULL,
    program     VARCHAR(100) NOT NULL,
    created_at  TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
ROWS = [
    (1, "WIT-AAAAAAA2", "Robin", "Sample", "robin@example.com", "calgary", "it", "networking",
     "2026-12-01 10:00:00.000000"),
    (2, "WIT-BBBBBBB3", "Zoë", "Ngô", "zoe@example.com", "edmonton", "business", "marketing",
     "2026-12-02 11:00:00.000000"),
    (5, "WIT-CCCCCCC4", "Kai", "Example", "kai@example.com", "lethbridge", "health", "nursing",
     "2026-12-03 12:00:00.000000"),
]  # fmt: skip
SELECT_ROWS = (
    "SELECT id, reference, first_name, last_name, email, campus, school, program, created_at "
    "FROM registrations ORDER BY id"
)


@pytest.fixture
def old_database(tmp_path) -> Path:
    path = tmp_path / "registrations.db"
    connection = sqlite3.connect(path)
    with connection:
        connection.executescript(LEGACY_SCHEMA)
        connection.executemany("INSERT INTO registrations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", ROWS)
    connection.close()
    return path


def read(path: Path, sql: str, params: tuple = ()) -> list[tuple]:
    connection = sqlite3.connect(path)
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_migration_keeps_every_row_and_adds_unique_keys(old_database):
    message = migration.run(old_database)
    assert "migrated 3 registration(s)" in message
    assert read(old_database, SELECT_ROWS) == ROWS
    keys = [key for (key,) in read(old_database, "SELECT submission_key FROM registrations")]
    assert keys == ["legacy-WIT-AAAAAAA2", "legacy-WIT-BBBBBBB3", "legacy-WIT-CCCCCCC4"]
    assert read(old_database, "PRAGMA integrity_check") == [("ok",)]


def test_migrated_table_matches_the_current_schema(old_database, tmp_path):
    migration.run(old_database)
    fresh = tmp_path / "fresh.db"
    connection = sqlite3.connect(fresh)
    connection.executescript(CURRENT_SCHEMA)
    connection.close()
    info = "PRAGMA table_info(registrations)"
    assert sorted(read(old_database, info)) == sorted(read(fresh, info))
    unique = "SELECT COUNT(*) FROM pragma_index_list('registrations') WHERE \"unique\" = 1"
    assert read(old_database, unique) == read(fresh, unique) == [(2,)]


def test_migrated_database_enforces_the_submission_key(old_database):
    migration.run(old_database)
    insert = (
        "INSERT INTO registrations (reference, submission_key, first_name, last_name, email, "
        "campus, school, program) VALUES (?, ?, 'N', 'M', 'n@example.com', 'calgary', 'it', "
        "'networking')"
    )
    connection = sqlite3.connect(old_database)
    try:
        connection.execute(insert, ("WIT-DDDDDDD5", "f" * 64))
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(insert, ("WIT-EEEEEEE6", "f" * 64))
        # New ids continue after the highest existing id.
        assert connection.execute("SELECT MAX(id) FROM registrations").fetchone() == (6,)
    finally:
        connection.close()


def test_backup_is_an_exact_copy_of_the_original(old_database):
    original = read(old_database, SELECT_ROWS)
    message = migration.run(old_database)
    [backup] = old_database.parent.glob("registrations.db.backup-*")
    assert str(backup) in message
    assert read(backup, SELECT_ROWS) == original
    assert "submission_key" not in str(read(backup, "PRAGMA table_info(registrations)"))


def test_dry_run_changes_nothing(old_database):
    before = digest(old_database)
    assert "no changes (dry run)" in migration.run(old_database, dry_run=True)
    assert digest(old_database) == before
    assert list(old_database.parent.iterdir()) == [old_database]


def test_second_run_changes_nothing(old_database):
    migration.run(old_database)
    before = digest(old_database)
    assert "nothing to do" in migration.run(old_database)
    assert digest(old_database) == before


def test_failed_copy_is_rolled_back(old_database, monkeypatch):
    before = read(old_database, SELECT_ROWS)
    monkeypatch.setattr(migration, "COPY_SQL", "INSERT INTO no_such_table VALUES (1)")
    with pytest.raises(sqlite3.OperationalError):
        migration.run(old_database)
    assert read(old_database, SELECT_ROWS) == before
    tables = read(old_database, "SELECT name FROM sqlite_master WHERE type = 'table'")
    assert ("registrations_migrated",) not in tables


def test_mismatched_copy_is_refused(old_database, monkeypatch):
    monkeypatch.setattr(
        migration,
        "COPY_SQL",
        migration.COPY_SQL.replace("ORDER BY id", "AND id < 5 ORDER BY id").replace(
            "FROM registrations", "FROM registrations WHERE 1 = 1"
        ),
    )
    with pytest.raises(migration.MigrationError):
        migration.run(old_database)
    assert len(read(old_database, SELECT_ROWS)) == 3
    assert "submission_key" not in str(read(old_database, "PRAGMA table_info(registrations)"))


def test_missing_database_is_not_created(tmp_path, capsys):
    path = tmp_path / "missing.db"
    assert migration.main(["--db", str(path)]) == 1
    assert not path.exists()
    assert "database unchanged" in capsys.readouterr().err


def test_database_without_the_table_is_refused(tmp_path):
    path = tmp_path / "empty.db"
    sqlite3.connect(path).close()
    with pytest.raises(migration.MigrationError, match="No 'registrations' table"):
        migration.run(path)


def test_output_contains_no_personal_data(old_database, capsys):
    assert migration.main(["--db", str(old_database)]) == 0
    output = capsys.readouterr().out
    for value in ("Robin", "Zoë", "robin@example.com", "WIT-AAAAAAA2"):
        assert value not in output


def test_db_argument_is_required():
    with pytest.raises(SystemExit):
        migration.main([])
