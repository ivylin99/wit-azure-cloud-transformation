"""Shared test data and helpers (imported by conftest.py and test modules)."""

import re

CSRF_INPUT = re.compile(r'name="csrf_token" value="([^"]+)"')
SUBMISSION_INPUT = re.compile(r'name="submission_token" value="([^"]+)"')

VALID_FORM = {
    "first_name": "Avery",
    "last_name": "Testcase",
    "email": "avery.testcase@example.com",
    "campus": "calgary",
    "school": "it",
    "program": "cloud-computing",
    "confirm": "yes",
}


def form_tokens(client) -> dict[str, str]:
    """Load the form, as a browser does, and return its hidden token fields."""
    html = client.get("/").get_data(as_text=True)
    return {
        "csrf_token": CSRF_INPUT.search(html).group(1),
        "submission_token": SUBMISSION_INPUT.search(html).group(1),
    }
