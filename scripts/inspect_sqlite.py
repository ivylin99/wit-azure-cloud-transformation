"""Read-only inspection of the local registration SQLite database.

Shows the tables, the registrations schema and the number of registrations.
Optionally lists the most recent references with their timestamps. Names and
email addresses are never printed.

    python scripts/inspect_sqlite.py                      # default local database
    python scripts/inspect_sqlite.py --db path/to/file.db
    python scripts/inspect_sqlite.py --recent 5           # latest 5 references

The database is opened with SQLite's read-only mode (`mode=ro`), so this script
cannot create, change or delete anything, and it never creates a missing file.
"""

import argparse
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DB = ROOT / "registration-app" / "instance" / "registrations.db"
TABLE = "registrations"
MAX_RECENT = 100


def connect_read_only(path: Path) -> sqlite3.Connection:
    """Open an existing database read-only. Raises FileNotFoundError if it is missing."""
    if not path.is_file():
        raise FileNotFoundError(path)
    # A file: URI with mode=ro refuses writes and never creates the file.
    return sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)


def list_tables(connection: sqlite3.Connection) -> list[str]:
    rows = connection.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' "
        "ORDER BY name"
    )
    return [name for (name,) in rows]


def table_columns(connection: sqlite3.Connection, table: str) -> list[tuple[str, str, bool]]:
    """Return (name, declared type, not null) for each column of `table`."""
    # PRAGMA arguments cannot be bound as parameters; `table` is a fixed constant.
    rows = connection.execute(f"PRAGMA table_info({table})")
    return [(name, col_type, bool(not_null)) for _cid, name, col_type, not_null, *_ in rows]


def unique_columns(connection: sqlite3.Connection, table: str) -> list[str]:
    columns = []
    for _seq, index_name, is_unique, *_ in connection.execute(f"PRAGMA index_list({table})"):
        if is_unique:
            columns += [row[2] for row in connection.execute(f"PRAGMA index_info({index_name})")]
    return columns


def registration_count(connection: sqlite3.Connection) -> int:
    return connection.execute("SELECT COUNT(*) FROM registrations").fetchone()[0]


def recent_references(connection: sqlite3.Connection, limit: int) -> list[tuple[str, str]]:
    """Latest references and timestamps only: no names or email addresses."""
    return connection.execute(
        "SELECT reference, created_at FROM registrations ORDER BY created_at DESC, id DESC LIMIT ?",
        (limit,),
    ).fetchall()


def report(path: Path, recent: int = 0) -> str:
    connection = connect_read_only(path)
    try:
        lines = [f"Database: {path}", "Mode: read-only", ""]
        tables = list_tables(connection)
        lines.append("Tables: " + (", ".join(tables) if tables else "(none)"))
        if TABLE not in tables:
            lines.append(f"The '{TABLE}' table does not exist in this database.")
            return "\n".join(lines)

        unique = set(unique_columns(connection, TABLE))
        lines += ["", f"Schema of '{TABLE}':"]
        for name, col_type, not_null in table_columns(connection, TABLE):
            flags = ("NOT NULL" if not_null else "", "UNIQUE" if name in unique else "")
            lines.append(f"  {name:<12} {col_type:<14} {' '.join(filter(None, flags))}".rstrip())

        lines += ["", f"Registrations: {registration_count(connection)}"]
        if recent:
            rows = recent_references(connection, recent)
            lines += ["", f"Latest {len(rows)} reference(s) (names and emails are not shown):"]
            lines += [f"  {reference}  {created_at}" for reference, created_at in rows]
        return "\n".join(lines)
    finally:
        connection.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--db",
        type=Path,
        default=DEFAULT_DB,
        help=f"SQLite file to inspect (default: {DEFAULT_DB.relative_to(ROOT)})",
    )
    parser.add_argument(
        "--recent",
        type=int,
        default=0,
        metavar="N",
        help=f"also list the N latest references and timestamps (1-{MAX_RECENT})",
    )
    args = parser.parse_args(argv)
    if not 0 <= args.recent <= MAX_RECENT:
        parser.error(f"--recent must be between 0 and {MAX_RECENT}")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        print(report(args.db, args.recent))
    except FileNotFoundError:
        print(f"Database not found: {args.db}", file=sys.stderr)
        print("Start the registration app once to create it.", file=sys.stderr)
        return 1
    except sqlite3.DatabaseError as exc:
        print(f"Could not read {args.db}: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
