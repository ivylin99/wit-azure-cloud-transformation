"""WIT Student Registration application.

Routes
  GET  /              registration form
  POST /register      validate, save, then redirect (Post/Redirect/Get)
  GET  /confirmation  confirmation for the registration made in this browser session
  GET  /health        health check for App Service
"""

import os
import time
from pathlib import Path

from flask import Flask, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

import content
import database
import security
from config import get_config
from forms import FormResult, validate_registration
from services import RegistrationSaveError, create_registration, find_registration

LAST_REFERENCE_KEY = "last_registration_reference"
LAST_SAVED_AT_KEY = "last_registration_saved_at"
DUPLICATE_NOTICE_KEY = "duplicate_submission_notice"
MIN_PRODUCTION_SECRET_LENGTH = 32

SAVE_FAILED_MESSAGE = (
    "We could not save your registration. Nothing was submitted. Please try again in a moment."
)
STALE_FORM_MESSAGE = (
    "This form was already submitted or is out of date, so it was not saved again. "
    "Check your details below and submit the form if you want to register again."
)


def current_time() -> int:
    """Seconds since the epoch (a function so tests can move the clock)."""
    return int(time.time())


def create_app(config_name: str | None = None, overrides: dict | None = None) -> Flask:
    app = Flask(__name__)
    config_name = config_name or os.environ.get("APP_ENV", "development")
    app.config.from_object(get_config(config_name))
    if overrides:
        app.config.update(overrides)

    if not app.config.get("SECRET_KEY"):
        raise RuntimeError("SECRET_KEY must be set (App Service application setting).")
    if config_name == "production" and len(app.config["SECRET_KEY"]) < MIN_PRODUCTION_SECRET_LENGTH:
        raise RuntimeError(
            f"SECRET_KEY must be at least {MIN_PRODUCTION_SECRET_LENGTH} characters in production."
        )
    if not app.config.get("DATABASE_URL"):
        if config_name == "production":
            raise RuntimeError("DATABASE_URL must be set in production.")
        Path(app.instance_path).mkdir(parents=True, exist_ok=True)
        app.config["DATABASE_URL"] = f"sqlite:///{Path(app.instance_path) / 'registrations.db'}"
    app.config["INFORMATION_APP_URL"] = security.validate_public_url(
        app.config["INFORMATION_APP_URL"], "INFORMATION_APP_URL"
    )

    database.init_app(app)
    app.before_request(security.protect_from_csrf)
    app.after_request(security.set_security_headers)

    @app.context_processor
    def inject_site_globals():
        return {
            "institution_name": content.INSTITUTION_NAME,
            "institution_short": content.INSTITUTION_SHORT,
            "information_url": app.config["INFORMATION_APP_URL"],
            "csrf_token": security.get_csrf_token,
            "submission_token": security.get_submission_token,
        }

    def confirmed_reference() -> str | None:
        """The reference saved by this browser session, if its confirmation has not expired.

        The save time is kept in the signed session cookie, so it cannot be changed by
        the browser; the server decides whether the confirmation is still available.
        """
        reference = session.get(LAST_REFERENCE_KEY)
        saved_at = session.get(LAST_SAVED_AT_KEY)
        if not reference or not isinstance(saved_at, int):
            return None
        age = current_time() - saved_at
        if 0 <= age <= app.config["CONFIRMATION_LIFETIME"].total_seconds():
            return reference
        for key in (LAST_REFERENCE_KEY, LAST_SAVED_AT_KEY, DUPLICATE_NOTICE_KEY):
            session.pop(key, None)
        return None

    def render_form(result: FormResult | None = None, status: int = 200, alert: str | None = None):
        result = result or FormResult()
        return (
            render_template(
                "index.html",
                values=result.values,
                errors=result.errors,
                error_list=result.ordered_errors(),
                alert=alert,
                campuses=content.CAMPUSES,
                schools=content.SCHOOLS,
            ),
            status,
        )

    @app.get("/")
    def index():
        return render_form()

    @app.post("/register")
    def register():
        token_state = security.check_submission_token(
            request.form.get(security.SUBMISSION_FORM_FIELD, "")
        )
        if token_state == security.ALREADY_SUBMITTED and confirmed_reference():
            # The same form again (Back button, second click): show the original
            # confirmation instead of saving a duplicate.
            session[DUPLICATE_NOTICE_KEY] = True
            return redirect(url_for("confirmation"), code=303)

        result = validate_registration(request.form)
        if token_state != security.FRESH:
            # Out-of-date form: save nothing, show the values with a new token.
            return render_form(result, status=409, alert=STALE_FORM_MESSAGE)
        if not result.is_valid:
            return render_form(result, status=400)  # token stays valid for the correction
        try:
            reference = create_registration(database.get_session_factory(), result.values)
        except (SQLAlchemyError, RegistrationSaveError) as exc:
            # Log the failure type only: never the submitted personal data.
            # The token is not consumed, so the same form can be sent again.
            app.logger.error("Registration could not be saved (%s).", type(exc).__name__)
            return render_form(result, status=503, alert=SAVE_FAILED_MESSAGE)

        # Committed: only now is the submission token used up.
        security.consume_submission_token()
        # Post/Redirect/Get: the reference travels in the signed session cookie,
        # never in the URL, and refreshing the confirmation page re-sends a GET.
        session[LAST_REFERENCE_KEY] = reference
        session[LAST_SAVED_AT_KEY] = current_time()
        session.pop(DUPLICATE_NOTICE_KEY, None)
        return redirect(url_for("confirmation"), code=303)

    @app.get("/register")
    def register_get():
        return redirect(url_for("index"))

    @app.get("/confirmation")
    def confirmation():
        reference = confirmed_reference()
        registration = (
            find_registration(database.get_session_factory(), reference) if reference else None
        )
        if registration is None:
            return redirect(url_for("index"))
        return render_template(
            "success.html",
            duplicate_notice=session.pop(DUPLICATE_NOTICE_KEY, False),
            confirmation_minutes=int(app.config["CONFIRMATION_LIFETIME"].total_seconds() // 60),
            registration=registration,
            campus=content.campus_label(registration.campus),
            school=content.school_label(registration.school),
            program=content.program_label(registration.program),
        )

    @app.get("/health")
    def health():
        return {"status": "ok"}

    def error_page(status: int, title: str, message: str):
        return render_template("error.html", status=status, title=title, message=message), status

    @app.errorhandler(400)
    def bad_request(error):
        if getattr(error, "description", None) == "csrf":
            return error_page(
                400,
                "Your session has expired",
                "For your security, the form could not be submitted. "
                "Please return to the form and submit it again.",
            )
        return error_page(400, "Request could not be processed", "Please try again.")

    @app.errorhandler(404)
    def not_found(_error):
        return error_page(404, "Page not found", "The page you requested does not exist.")

    @app.errorhandler(405)
    def method_not_allowed(_error):
        return error_page(405, "Request not supported", "Please use the registration form.")

    @app.errorhandler(413)
    def too_large(_error):
        return error_page(413, "Submission too large", "Please check your details and try again.")

    @app.errorhandler(500)
    def server_error(_error):
        return error_page(
            500, "Something went wrong", "An unexpected error occurred. Please try again later."
        )

    return app


# Entry point for gunicorn on Azure App Service: `gunicorn app:app`
app = create_app()

if __name__ == "__main__":
    app.run(port=5001)
