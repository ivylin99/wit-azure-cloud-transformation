import re

from content import CAMPUSES, SCHOOLS


def test_registration_page_loads(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "Register as a WIT student" in response.get_data(as_text=True)


def test_health_endpoint(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_campus_options_present(client):
    html = client.get("/").get_data(as_text=True)
    for code, label in (
        ("calgary", "Calgary"),
        ("edmonton", "Edmonton"),
        ("lethbridge", "Lethbridge"),
    ):
        assert f'<option value="{code}">{label}' in html
    assert len(CAMPUSES) == 3


def test_school_options_present(client):
    html = client.get("/").get_data(as_text=True)
    for name in ("School of IT", "School of Business", "School of Health", "School of Hospitality"):
        assert f">{name}</option>" in html


def test_programs_grouped_by_school_for_no_javascript_fallback(client):
    html = client.get("/").get_data(as_text=True)
    for school in SCHOOLS:
        assert f'<optgroup label="{school.label}" data-school="{school.code}">' in html
        for program in school.programs:
            assert f'value="{program.code}"' in html
    assert "Demo content" in html


def test_form_fields_have_labels_and_required(client):
    html = client.get("/").get_data(as_text=True)
    for name in ("first_name", "last_name", "email", "campus", "school", "program", "confirm"):
        assert f'for="field-{name}"' in html
        assert f'id="field-{name}"' in html
    assert html.count(" required") >= 7
    assert 'type="email"' in html
    assert 'autocomplete="given-name"' in html


def test_form_collects_only_the_required_fields(client):
    # Data minimization: no password, date of birth, ID, address or payment fields.
    html = client.get("/").get_data(as_text=True)
    names = set(re.findall(r'<(?:input|select|textarea)[^>]*\sname="([^"]+)"', html))
    expected = {"csrf_token", "submission_token", "first_name", "last_name", "email"}
    expected |= {"campus", "school", "program"}
    assert names == expected | {"confirm"}
    assert 'type="password"' not in html


def test_csrf_token_rendered_in_form(client):
    html = client.get("/").get_data(as_text=True)
    assert 'name="csrf_token"' in html


def test_disclaimer_and_navigation(client):
    html = client.get("/").get_data(as_text=True)
    assert "fictional institution" in html
    assert "not an application for admission" in html
    assert "Back to " in html


def test_get_register_redirects_to_form(client):
    response = client.get("/register")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def test_unknown_page_uses_generic_error_page(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert "Page not found" in response.get_data(as_text=True)


def test_static_assets_are_served(client):
    for path in (
        "/static/css/tokens.css",
        "/static/css/components.css",
        "/static/css/style.css",
        "/static/js/main.js",
        "/static/images/favicon.svg",
    ):
        assert client.get(path).status_code == 200, path


def test_single_h1_on_each_page(client, submit):
    assert client.get("/").get_data(as_text=True).count("<h1") == 1
    confirmation = submit(follow_redirects=True).get_data(as_text=True)
    assert confirmation.count("<h1") == 1
