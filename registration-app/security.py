"""Security helpers: CSRF protection, one-time submission tokens, URL validation
and response headers.

CSRF uses the "synchronizer token" pattern without an extra dependency: a random
token is stored in Flask's signed session cookie and embedded in the form; a POST
is accepted only when both match.

The submission token is a second hidden field that can be used once. It is
consumed only after a registration has been committed, so a re-submitted copy of
a form that was already saved (Back button, refresh of the POST, a second click)
is recognised instead of creating a duplicate. Validation errors and database
failures leave it unused, so the form can be corrected and sent again.
"""

import hmac
import secrets
from urllib.parse import urlparse

from flask import abort, current_app, request, session

CSRF_SESSION_KEY = "_csrf_token"
CSRF_FORM_FIELD = "csrf_token"

SUBMISSION_SESSION_KEY = "_submission_token"
SUBMITTED_SESSION_KEY = "_submitted_token"
SUBMISSION_FORM_FIELD = "submission_token"

# check_submission_token() results
FRESH = "fresh"  # current token: this form has not been saved yet
ALREADY_SUBMITTED = "already_submitted"  # the token of the last saved registration
STALE = "stale"  # missing, unknown or older token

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


def tokens_match(expected: object, submitted: str) -> bool:
    """Constant-time comparison that also copes with malformed (non-ASCII) input.

    hmac.compare_digest() raises TypeError for str values containing non-ASCII
    characters, which turned a malformed token into a server error; bytes avoid that.
    """
    if not expected:
        return False
    return hmac.compare_digest(str(expected).encode(), submitted.encode())


def get_csrf_token() -> str:
    token = session.get(CSRF_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[CSRF_SESSION_KEY] = token
    return token


def get_submission_token() -> str:
    """Token for the next registration form; a new one is issued after each save."""
    token = session.get(SUBMISSION_SESSION_KEY)
    if not token:
        token = secrets.token_urlsafe(16)
        session[SUBMISSION_SESSION_KEY] = token
    return token


def check_submission_token(submitted: str) -> str:
    if tokens_match(session.get(SUBMISSION_SESSION_KEY), submitted):
        return FRESH
    if tokens_match(session.get(SUBMITTED_SESSION_KEY), submitted):
        return ALREADY_SUBMITTED
    return STALE


def consume_submission_token() -> None:
    """Call only after a successful commit: the next form gets a new token."""
    session[SUBMITTED_SESSION_KEY] = session.pop(SUBMISSION_SESSION_KEY, None)


def protect_from_csrf() -> None:
    """before_request hook: reject state-changing requests without a valid token."""
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return
    expected = session.get(CSRF_SESSION_KEY)
    submitted = request.form.get(CSRF_FORM_FIELD, "")
    if not tokens_match(expected, submitted):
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
