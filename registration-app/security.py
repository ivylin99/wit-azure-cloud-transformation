"""Security helpers: CSRF protection, URL validation and response headers.

CSRF uses the "synchronizer token" pattern without an extra dependency: a random
token is stored in Flask's signed session cookie and embedded in the form; a POST
is accepted only when both match.
"""

import hmac
import secrets
from urllib.parse import urlparse

from flask import abort, current_app, request, session

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FORM_FIELD = "csrf_token"

# Everything is served from this app's own origin: no inline scripts or styles,
# no external fonts or third-party assets. Forms may only post back to this app.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'"
)


def validate_public_url(url: str, setting: str) -> str:
    """Accept only absolute http(s) URLs, so a bad setting cannot inject javascript: links."""
    parsed = urlparse(url or "")
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"{setting} must be an absolute http(s) URL, got {url!r}")
    return url.rstrip("/")


def get_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def protect_from_csrf() -> None:
    """before_request hook: reject state-changing requests without a valid token."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    expected = session.get(CSRF_SESSION_KEY)
    submitted = request.form.get(CSRF_FORM_FIELD, "")
    if not expected or not hmac.compare_digest(str(expected), submitted):
        abort(400, description="csrf")


def set_security_headers(response):
    response.headers.setdefault("Content-Security-Policy", CONTENT_SECURITY_POLICY)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("X-Frame-Options", "DENY")
    # Pages may contain personal data the user just typed: do not store them in caches.
    if response.mimetype == "text/html":
        response.headers.setdefault("Cache-Control", "no-store")
    return response
