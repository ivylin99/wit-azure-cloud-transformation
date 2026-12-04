from app import create_app


def test_home_page_returns_200(client):
    response = client.get("/")
    assert response.status_code == 200
    assert response.mimetype == "text/html"


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_unknown_route_returns_404(client):
    assert client.get("/does-not-exist").status_code == 404


def test_static_assets_are_served(client):
    for path in (
        "/static/css/tokens.css",
        "/static/css/components.css",
        "/static/css/style.css",
        "/static/js/main.js",
    ):
        assert client.get(path).status_code == 200, path


def test_security_headers(client):
    headers = client.get("/").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_flask_debug_variable_does_not_enable_debug_mode(monkeypatch):
    # Regression: Flask reads FLASK_DEBUG when the app is created, so a stray
    # FLASK_DEBUG=1 app setting would have enabled debug mode under gunicorn.
    monkeypatch.setenv("FLASK_DEBUG", "1")
    assert create_app().debug is False
