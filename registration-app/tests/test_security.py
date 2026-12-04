def test_security_headers_on_html(client):
    headers = client.get("/").headers
    csp = headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "form-action 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert headers["Cache-Control"] == "no-store"


def test_security_headers_on_error_and_health(client):
    for path in ("/does-not-exist", "/health"):
        assert client.get(path).headers["X-Frame-Options"] == "DENY"


def test_session_cookie_flags(client):
    client.get("/")
    cookie = client.get_cookie("wit_registration_session")
    assert cookie is not None
    assert cookie.http_only is True
    assert cookie.same_site == "Lax"


def test_post_without_csrf_token_is_rejected(client, registrations):
    client.get("/")
    response = client.post("/register", data={"first_name": "Avery"})
    assert response.status_code == 400
    assert "Your session has expired" in response.get_data(as_text=True)
    assert registrations.count() == 0


def test_post_with_wrong_csrf_token_is_rejected(submit, registrations):
    response = submit(csrf_token="forged-token")
    assert response.status_code == 400
    assert registrations.count() == 0


def test_post_without_session_is_rejected(app, registrations):
    # A cross-site request has no session cookie, so it cannot carry a matching token.
    response = app.test_client().post("/register", data={"csrf_token": "anything"})
    assert response.status_code == 400
    assert registrations.count() == 0


def test_post_with_valid_csrf_token_is_accepted(submit, registrations):
    assert submit().status_code == 303
    assert registrations.count() == 1


def test_script_in_name_is_rejected_and_escaped(submit, registrations):
    response = submit(first_name="<script>alert(1)</script>")
    html = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert registrations.count() == 0


def test_sql_injection_text_is_treated_as_data(submit, registrations):
    # Not a valid name (fails validation), and never executed as SQL either way.
    submit(last_name="Robert'); DROP TABLE registrations;--")
    assert registrations.count() == 0
    assert submit(last_name="O'Brien").status_code == 303
    assert registrations.count() == 1


def test_oversized_request_is_rejected(client, csrf_token):
    response = client.post("/register", data={"csrf_token": csrf_token, "first_name": "A" * 20_000})
    assert response.status_code == 413


def test_no_personal_data_in_redirect_url(submit):
    response = submit()
    assert response.headers["Location"] == "/confirmation"


def test_malformed_csrf_token_is_rejected_not_a_server_error(client, registrations):
    # Regression: non-ASCII input made hmac.compare_digest raise TypeError (HTTP 500).
    client.get("/")
    response = client.post("/register", data={"csrf_token": "tökén-✓"})
    assert response.status_code == 400
    assert "Your session has expired" in response.get_data(as_text=True)
    assert registrations.count() == 0


def test_malformed_submission_token_is_treated_as_stale(submit, registrations):
    response = submit(submission_token="tökén-✓")
    assert response.status_code == 409
    assert registrations.count() == 0
