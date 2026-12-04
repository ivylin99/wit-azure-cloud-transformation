"""Root conftest: loaded before any test module imports app.py.

app.py builds a module-level `app` for gunicorn. Forcing the testing
configuration here means that import uses an in-memory database, so the test
suite never creates or modifies the local development database
(instance/registrations.db).
"""

import os

os.environ["APP_ENV"] = "testing"
