-- WIT Student Registration: SQLite schema (local development)
-- Reference script. The app creates this table itself from registration-app/models.py
-- on first start (SQLAlchemy create_all), so running this script is optional.
-- Columns, lengths and the UNIQUE reference must match the model (checked by
-- registration-app/tests/test_database.py).
-- No passwords or sensitive personal information are stored.

CREATE TABLE IF NOT EXISTS registrations (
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
