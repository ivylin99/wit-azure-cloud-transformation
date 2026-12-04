import pytest

from app import DEFAULT_REGISTRATION_APP_URL, create_app, validate_registration_url


def registration_hrefs(page, url):
    return [link["href"] for link in page.links if link.get("href") == url]


def test_default_registration_url_is_local(page):
    # Hero button, CTA panel button and footer link.
    assert len(registration_hrefs(page, DEFAULT_REGISTRATION_APP_URL)) == 3


def test_registration_url_from_config(make_client):
    url = "https://registration.example.test"
    html = make_client(REGISTRATION_APP_URL=url).get("/").get_data(as_text=True)
    assert html.count(f'href="{url}"') == 3
    assert DEFAULT_REGISTRATION_APP_URL not in html


def test_registration_url_from_environment(monkeypatch):
    monkeypatch.setenv("REGISTRATION_APP_URL", "https://env.example.test/")
    app = create_app({"TESTING": True})
    assert app.config["REGISTRATION_APP_URL"] == "https://env.example.test"


@pytest.mark.parametrize(
    "bad_url", ["javascript:alert(1)", "registration.example.test", "ftp://example.test", ""]
)
def test_invalid_registration_url_is_rejected(bad_url):
    with pytest.raises(ValueError):
        validate_registration_url(bad_url)
