"""/health (liveness) and /health/ready (database connectivity)."""

import logging

from sqlalchemy import inspect

import database
from app import create_app

PRODUCTION = {"SECRET_KEY": "x" * 32}


def unreachable_app(tmp_path):
    # SQLite cannot open a file in a folder that does not exist: a real connection failure.
    missing = tmp_path / "no-such-folder" / "registrations.db"
    return create_app("production", {**PRODUCTION, "DATABASE_URL": f"sqlite:///{missing}"}), missing


def test_ready_when_the_database_answers(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready"}


def test_not_ready_when_the_database_is_unavailable(tmp_path, caplog):
    app, missing = unreachable_app(tmp_path)
    with caplog.at_level(logging.WARNING):
        response = app.test_client().get("/health/ready")
    assert response.status_code == 503
    assert response.get_json() == {"status": "unavailable"}
    body = response.get_data(as_text=True)
    for leak in ("OperationalError", "sqlite", str(missing), "registrations.db"):
        assert leak not in body
    assert "Readiness check failed (OperationalError)." in caplog.text
    assert str(missing) not in caplog.text


def test_liveness_does_not_depend_on_the_database(tmp_path):
    app, _ = unreachable_app(tmp_path)
    response = app.test_client().get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_readiness_returns_connections_to_the_pool(tmp_path):
    app = create_app("testing", {"DATABASE_URL": f"sqlite:///{tmp_path / 'pool.db'}"})
    client = app.test_client()
    for _ in range(5):
        assert client.get("/health/ready").status_code == 200
    with app.app_context():
        assert database.get_engine().pool.checkedout() == 0

    broken, _ = unreachable_app(tmp_path)
    for _ in range(3):
        assert broken.test_client().get("/health/ready").status_code == 503
    with broken.app_context():
        assert database.get_engine().pool.checkedout() == 0


def test_readiness_writes_nothing_and_does_not_check_the_schema(tmp_path):
    # Production never creates tables. SELECT 1 still succeeds on an empty database:
    # readiness proves connectivity, not that the schema has been applied.
    database_file = tmp_path / "empty.db"
    app = create_app("production", {**PRODUCTION, "DATABASE_URL": f"sqlite:///{database_file}"})
    assert app.test_client().get("/health/ready").status_code == 200
    with app.app_context():
        assert inspect(database.get_engine()).get_table_names() == []


def test_confirmation_shows_a_generic_page_when_the_database_fails(app, client, submit, caplog):
    submit()
    with app.app_context():
        database.get_engine().dispose()
        with database.get_engine().begin() as connection:
            connection.exec_driver_sql("DROP TABLE registrations")
    with caplog.at_level(logging.ERROR):
        response = client.get("/confirmation")
    assert response.status_code == 503
    html = response.get_data(as_text=True)
    assert "temporarily unavailable" in html
    for leak in ("OperationalError", "no such table", "Traceback", "SELECT"):
        assert leak not in html
    assert "Database error (OperationalError)." in caplog.text
