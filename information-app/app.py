"""WIT Informational Website.

A single-page informational site with section navigation. Content is defined
in content.py; presentation lives in templates/ and static/.
"""

import os
from urllib.parse import urlparse

from flask import Flask, render_template

import content

DEFAULT_REGISTRATION_APP_URL = "http://127.0.0.1:5001"

# Everything is served from this app's own origin: no inline scripts,
# external fonts or third-party assets are used.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


def validate_registration_url(url: str) -> str:
    """Accept only absolute http(s) URLs, so a bad setting cannot inject javascript: links."""
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"REGISTRATION_APP_URL must be an absolute http(s) URL, got {url!r}")
    return url.rstrip("/")


def running_on_app_service() -> bool:
    """True inside Azure App Service, which sets WEBSITE_SITE_NAME for every app."""
    return bool(os.environ.get("WEBSITE_SITE_NAME"))


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(__name__)
    # Flask turns debug mode on when FLASK_DEBUG=1 is set, even under gunicorn.
    # Force it off; `flask run` re-applies FLASK_DEBUG for local development only.
    app.config["DEBUG"] = False
    app.config["REGISTRATION_APP_URL"] = os.environ.get("REGISTRATION_APP_URL")
    if test_config:
        app.config.update(test_config)
    if running_on_app_service():
        # On Azure the links must never fall back to the local default.
        url = app.config["REGISTRATION_APP_URL"] or ""
        if not url.startswith("https://"):
            raise RuntimeError("REGISTRATION_APP_URL must be set to an https:// URL on Azure.")
    if app.config["REGISTRATION_APP_URL"] is None:
        app.config["REGISTRATION_APP_URL"] = DEFAULT_REGISTRATION_APP_URL
    app.config["REGISTRATION_APP_URL"] = validate_registration_url(
        app.config["REGISTRATION_APP_URL"]
    )

    @app.context_processor
    def inject_site_globals():
        return {
            "institution_name": content.INSTITUTION_NAME,
            "institution_short": content.INSTITUTION_SHORT,
            "nav_items": content.NAV_ITEMS,
            "registration_url": app.config["REGISTRATION_APP_URL"],
        }

    @app.after_request
    def set_security_headers(response):
        response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Frame-Options", "DENY")
        return response

    @app.get("/")
    def index():
        return render_template("index.html", campuses=content.CAMPUSES, schools=content.SCHOOLS)

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


# Entry point for gunicorn on Azure App Service: `gunicorn app:app`
app = create_app()

if __name__ == "__main__":
    app.run(port=5050, debug=os.environ.get("FLASK_DEBUG") == "1")
