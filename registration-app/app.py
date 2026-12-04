"""WIT Student Registration application.

Phase 1 skeleton: application factory, configuration loading and placeholder
pages. Form handling, validation and persistence are implemented later.
"""

from flask import Flask, render_template

from config import get_config


def create_app(config_name: str | None = None) -> Flask:
    app = Flask(__name__)
    app.config.from_object(get_config(config_name))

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
    app.run(port=5001)
