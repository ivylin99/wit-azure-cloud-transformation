"""Test harness: run the real apps under gunicorn and talk to them over HTTP.

Every server runs from a freshly built deployment package (scripts/package_app.py),
so the tests also prove that each app works from its own folder alone. Servers bind
to 127.0.0.1 on free ports, use temporary databases and are always stopped, even
when a test fails. Waiting is done by polling /health with a deadline, never by
fixed sleeps.
"""

import http.client
import os
import re
import signal
import socket
import sqlite3
import subprocess
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[2]
SQLITE_SCHEMA = ROOT / "database" / "sqlite-schema.sql"
STARTUP_TIMEOUT = 30  # seconds for gunicorn to answer /health
REQUEST_TIMEOUT = 5  # seconds per HTTP request
SHUTDOWN_TIMEOUT = 15  # seconds for a graceful stop after SIGTERM
HIDDEN_TOKEN = re.compile(r'name="(csrf_token|submission_token)" value="([^"]+)"')


def free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def create_schema(database: Path) -> None:
    """Apply the SQL schema script, as an administrator would before deployment."""
    with sqlite3.connect(database) as connection:
        connection.executescript(SQLITE_SCHEMA.read_text())
    connection.close()


def form_tokens(html: str) -> dict[str, str]:
    """The hidden CSRF and one-time submission tokens of a registration form page."""
    tokens = dict(HIDDEN_TOKEN.findall(html))
    assert set(tokens) == {"csrf_token", "submission_token"}, "form tokens not found"
    return tokens


def query(database: Path, sql: str, params: tuple = ()) -> list[tuple]:
    connection = sqlite3.connect(f"{database.as_uri()}?mode=ro", uri=True)
    try:
        return connection.execute(sql, params).fetchall()
    finally:
        connection.close()


# ---------------------------------------------------------------------------
# HTTP client (standard library only)
# ---------------------------------------------------------------------------


@dataclass
class Response:
    status: int
    headers: http.client.HTTPMessage
    body: str

    def header(self, name: str) -> str | None:
        return self.headers.get(name)


@dataclass
class HttpClient:
    """A tiny browser stand-in that keeps cookies and never follows redirects.

    Production cookies carry the Secure flag. On Azure, TLS ends at the App Service
    front end and the app itself is reached over plain HTTP, so this client sends
    cookies back over HTTP to 127.0.0.1, as that front end would.
    """

    base_url: str
    cookies: dict[str, str] = field(default_factory=dict)
    raw_set_cookies: list[str] = field(default_factory=list)

    def request(self, method: str, path: str, form: dict | None = None) -> Response:
        parts = urlsplit(self.base_url)
        connection = http.client.HTTPConnection(parts.hostname, parts.port, timeout=REQUEST_TIMEOUT)
        headers = {}
        body = None
        if self.cookies:
            headers["Cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        if form is not None:
            body = urlencode(form)
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        try:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            text = response.read().decode("utf-8")
        finally:
            connection.close()
        for raw in response.headers.get_all("Set-Cookie") or []:
            self.raw_set_cookies.append(raw)
            for name, morsel in SimpleCookie(raw).items():
                self.cookies[name] = morsel.value
        return Response(response.status, response.headers, text)

    def get(self, path: str) -> Response:
        return self.request("GET", path)

    def post(self, path: str, form: dict) -> Response:
        return self.request("POST", path, form)


# ---------------------------------------------------------------------------
# gunicorn process management
# ---------------------------------------------------------------------------


@dataclass
class Server:
    process: subprocess.Popen
    url: str
    log_path: Path

    @property
    def log(self) -> str:
        return self.log_path.read_text(errors="replace")

    def stop(self) -> int:
        """Stop gracefully with SIGTERM; kill only if the deadline passes."""
        if self.process.poll() is None:
            self.process.send_signal(signal.SIGTERM)
            try:
                self.process.wait(timeout=SHUTDOWN_TIMEOUT)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=SHUTDOWN_TIMEOUT)
        return self.process.returncode


def gunicorn_env(**settings: str) -> dict[str, str]:
    """A minimal environment: no settings leak in from the developer's shell."""
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONDONTWRITEBYTECODE": "1"}
    env.update({name: value for name, value in settings.items() if value is not None})
    return env


def start_gunicorn(package: Path, port: int, env: dict, log_path: Path, workers: int = 1):
    command = [
        sys.executable,
        "-m",
        "gunicorn",
        "--bind",
        f"127.0.0.1:{port}",
        "--workers",
        str(workers),
        "--access-logfile",
        "-",
        "--graceful-timeout",
        "10",
        "app:app",
    ]
    with log_path.open("wb") as log_file:
        process = subprocess.Popen(  # noqa: S603 - fixed command, no shell
            command, cwd=package, env=env, stdout=log_file, stderr=subprocess.STDOUT
        )
    return Server(process, f"http://127.0.0.1:{port}", log_path)


def wait_until_healthy(server: Server) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT
    client = HttpClient(server.url)
    while time.monotonic() < deadline:
        if server.process.poll() is not None:
            raise RuntimeError(f"gunicorn exited during startup:\n{server.log}")
        try:
            if client.get("/health").status == 200:
                return
        except OSError:
            pass  # not listening yet
        time.sleep(0.1)  # polling interval, bounded by the deadline above
    raise TimeoutError(f"gunicorn did not become healthy in {STARTUP_TIMEOUT}s:\n{server.log}")


def wait_for_exit(server: Server, timeout: float = STARTUP_TIMEOUT) -> int:
    """For servers expected to fail at startup: return their exit code."""
    try:
        return server.process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        server.stop()
        message = f"gunicorn kept running although startup should fail:\n{server.log}"
        raise AssertionError(message) from None


@contextmanager
def running(package: Path, env: dict, log_path: Path, port: int | None = None, workers: int = 1):
    """Start gunicorn, wait for /health, yield the server and always stop it."""
    server = start_gunicorn(package, port or free_port(), env, log_path, workers)
    try:
        wait_until_healthy(server)
        yield server
    finally:
        server.stop()
