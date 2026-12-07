-- WIT Student Registration: SQLite schema (local development and tests)
-- Reference script. In development the app creates this table itself from
-- registration-app/models.py on first start (SQLAlchemy create_all), so running this
-- script is optional; the gunicorn integration tests apply it to a fresh database.
-- Columns, lengths and UNIQUE constraints must match the model (checked by
-- registration-app/tests/test_database.py).
-- No passwords or sensitive personal information are stored.
--
-- A development database created before submission_key existed must be migrated:
-- see scripts/migrate_sqlite_submission_key.py (it backs the file up first).

CREATE TABLE IF NOT EXISTS registrations (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    reference       VARCHAR(20)  NOT NULL UNIQUE,
    -- SHA-256 (hex) of the form's one-time submission token: one row per form
    submission_key  VARCHAR(64)  NOT NULL UNIQUE,
    first_name      VARCHAR(100) NOT NULL,
    last_name       VARCHAR(100) NOT NULL,
    email           VARCHAR(254) NOT NULL,
    campus          VARCHAR(50)  NOT NULL,
    school          VARCHAR(50)  NOT NULL,
    program         VARCHAR(100) NOT NULL,
    created_at      TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP
);
