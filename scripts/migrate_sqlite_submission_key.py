"""Add the submission_key column to a local registration SQLite database.

Registrations created before the database-level duplicate protection have no
submission key. This script rebuilds the registrations table with the current
schema (database/sqlite-schema.sql) and gives every existing row a unique legacy
key ("legacy-" + its reference), which can never match a new key (64 hex digits).
Ids, references, names, emails, codes and timestamps are copied unchanged.

    python scripts/migrate_sqlite_submission_key.py --db path/to/copy.db --dry-run
    python scripts/migrate_sqlite_submission_key.py --db path/to/copy.db

Safety:
  - --db is required: the script never picks a database on its own.
  - A backup copy (<file>.backup-<UTC time>) is written before any change.
  - The rebuild runs in one transaction: on any error nothing is changed.
  - Row counts and every copied value are compared before the change is committed.
  - Running it again on a migrated database changes nothing.
  - Nothing personal is printed: only counts and file names.
Only the standard library is used. It is for local SQLite files only; a new Azure
SQL database is created with the current schema (database/azure-sql-schema.sql).
"""

import argparse
import sqlite3
import sys
from datetime import UTC, datetime
from pathlib import Path

TABLE = "registrations"
COPIED_COLUMNS = (
    "id",
    "reference",
    "first_name",
    "last_name",
    "email",
    "campus",
    "school",
    "program",
    "created_at",
)
NEW_TABLE_SQL = """
CREATE TABLE registrations_migrated (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    reference       VARCHAR(20)  NOT NULL UNIQUE,
    submission_key  VARCHAR(64)  NOT NULL UNIQUE,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(254) NOT NULL,
    campus          VARCHAR(50)  NOT NULL,
    school          VARCHAR(50)  NOT NULL,
    program         VARCHAR(100) NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
COLUMNS = ", ".join(COPIED_COLUMNS)
COPY_SQL = (
    f"INSERT INTO registrations_migrated ({COLUMNS}, submission_key) "  # noqa: S608 - constants
    f"SELECT {COLUMNS}, 'legacy-' || reference FROM registrations ORDER BY id"
)
COMPARE_SQL = (
    f"SELECT COUNT(*) FROM (SELECT {COLUMNS} FROM registrations "  # noqa: S608 - constants
    f"EXCEPT SELECT {COLUMNS} FROM registrations_migrated)"
)


class MigrationError(Exception):
    pass


def columns(connection: sqlite3.Connection) -> list[str]:
    return [row[1] for row in connection.execute("PRAGMA table_info(registrations)")]


def needs_migration(connection: sqlite3.Connection) -> bool:
    found = columns(connection)
    if not found:
        raise MigrationError(f"No '{TABLE}' table in this database.")
    missing = set(COPIED_COLUMNS) - set(found)
    if missing:
        raise MigrationError(f"Unexpected schema: missing columns {sorted(missing)}.")
    return "submission_key" not in found


def backup(path: Path) -> Path:
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    target = path.with_name(f"{path.name}.backup-{stamp}")
    if target.exists():
        raise MigrationError(f"Backup file already exists: {target}")
    source = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)  # consistent copy, also of a database in use
    finally:
        destination.close()
        source.close()
    return target


def migrate(connection: sqlite3.Connection) -> int:
    """Rebuild the table inside one transaction; return the number of rows copied."""
    connection.execute("BEGIN IMMEDIATE")  # also blocks other writers meanwhile
    try:
        before = connection.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]
        connection.execute(NEW_TABLE_SQL)
        connection.execute(COPY_SQL)
        after = connection.execute("SELECT COUNT(*) FROM registrations_migrated").fetchone()[0]
        different = connection.execute(COMPARE_SQL).fetchone()[0]
        if after != before or different:
            raise MigrationError("Copied rows do not match the original rows.")
        connection.execute("DROP TABLE registrations")
        connection.execute("ALTER TABLE registrations_migrated RENAME TO registrations")
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise
    return after


def run(path: Path, dry_run: bool = False) -> str:
    if not path.is_file():
        raise MigrationError(f"Database not found: {path}")
    connection = sqlite3.connect(path, isolation_level=None)
    try:
        if not needs_migration(connection):
            return f"{path}: already has submission_key; nothing to do."
        count = connection.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]
        if dry_run:
            return f"{path}: needs migration ({count} registration(s)); no changes (dry run)."
        saved = backup(path)
        copied = migrate(connection)
        result = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if result != "ok":
            raise MigrationError(f"Integrity check failed: {result}. Restore {saved}.")
        return f"{path}: migrated {copied} registration(s). Backup: {saved}"
    finally:
        connection.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", type=Path, required=True, help="SQLite file to migrate")
    parser.add_argument("--dry-run", action="store_true", help="report only, change nothing")
    args = parser.parse_args(argv)
    try:
        print(run(args.db, args.dry_run))
    except (MigrationError, sqlite3.DatabaseError) as exc:
        print(f"Migration failed, database unchanged: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
