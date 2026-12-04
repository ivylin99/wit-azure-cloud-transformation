"""WIT Informational Website.

Phase 1 skeleton: application factory and a placeholder home page only.
Page sections are implemented in a later phase.
"""

import os

from flask import Flask, render_template


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["REGISTRATION_APP_URL"] = os.environ.get(
        "REGISTRATION_APP_URL", "http://127.0.0.1:5001"
    )

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


# Entry point for gunicorn on Azure App Service: `gunicorn app:app`
app = create_app()

if __name__ == "__main__":
    app.run(port=5000, debug=os.environ.get("FLASK_DEBUG") == "1")
