from html.parser import HTMLParser

import pytest

from app import create_app


class PageParser(HTMLParser):
    """Collects the elements the tests inspect, using only the standard library."""

    def __init__(self):
        super().__init__()
        self.links: list[dict] = []
        self.headings: list[str] = []
        self.ids: set[str] = set()
        self.nav_links: list[str] = []
        self._in_primary_nav = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.headings.append(tag)
        if tag == "nav" and attrs.get("aria-label") == "Primary":
            self._in_primary_nav = True
        if tag == "a":
            self.links.append(attrs)
            if self._in_primary_nav and "data-nav-link" in attrs:
                self.nav_links.append(attrs["href"])

    def handle_endtag(self, tag):
        if tag == "nav":
            self._in_primary_nav = False


@pytest.fixture
def make_client():
    def _make(**config):
        app = create_app({"TESTING": True, **config})
        return app.test_client()

    return _make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def home(client):
    response = client.get("/")
    assert response.status_code == 200
    return response.get_data(as_text=True)


@pytest.fixture
def page(home):
    parser = PageParser()
    parser.feed(home)
    return parser
