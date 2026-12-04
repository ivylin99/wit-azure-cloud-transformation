# CI and Deployment Readiness (Phase 4)

> **Status:** implemented, verified locally and passing on GitHub Actions (first run
> 2026-12-04 UTC, all five jobs successful). **No Azure resources exist and nothing is
> deployed.**

## Contents

1. [Key concepts](#1-key-concepts)
2. [GitHub Actions workflow](#2-github-actions-workflow)
3. [Running the checks locally](#3-running-the-checks-locally)
4. [Gunicorn: production server](#4-gunicorn-production-server)
5. [HTTP integration tests](#5-http-integration-tests)
6. [Independent deployment packages](#6-independent-deployment-packages)
7. [Dependency vulnerability scanning](#7-dependency-vulnerability-scanning)
8. [Configuration matrix](#8-configuration-matrix)
9. [Health and readiness](#9-health-and-readiness)
10. [SQLite inspection utility](#10-sqlite-inspection-utility)
11. [Production limitations review](#11-production-limitations-review)
12. [Phase 5 readiness checklist](#12-phase-5-readiness-checklist)

## 1. Key concepts

| Concept | Meaning in this project |
|---|---|
| **Continuous Integration (CI)** | Every push and pull request is checked automatically (lint, tests, security scan), so problems are found before code is merged |
| **Continuous Delivery vs Continuous Deployment (CD)** | *Delivery*: every change that passes CI is ready to release, but a person decides when to deploy. *Deployment*: every passing change is released automatically. This project does **neither yet**: CI only builds and tests. Deployment will be a manual, reviewed step in Phase 8 |
| **GitHub Actions** | GitHub's built-in automation service. Workflows are YAML files in `.github/workflows/` |
| **Workflow, runner, job, step** | A *workflow* (`ci.yml`) is started by *triggers* (push, pull request, manual). It contains *jobs*; each job runs on a fresh virtual machine called a *runner* (here GitHub-hosted Ubuntu). A job is a list of *steps*: either an action (`actions/checkout`) or a shell command |
| **WSGI** | The Python standard interface between web servers and web apps. A Flask `app` object is a WSGI application |
| **Gunicorn** | A production WSGI server. It starts several worker processes, each running the Flask app, and handles signals for clean restarts. Flask's built-in server is for development only |
| **Integration testing** | Testing parts together through their real interfaces. Here: real gunicorn processes, real HTTP requests, a real SQLite file, instead of Flask's in-process test client |
| **Deployment artifact** | The exact set of files that gets deployed. Here: one package per app, built by `scripts/package_app.py` |
| **Dependency vulnerability scanning** | Comparing the third-party packages the apps depend on with a database of publicly known security vulnerabilities |
| **Liveness vs readiness** | *Liveness*: is the process up and answering? *Readiness*: can it do its real work (for example, reach the database)? See [section 9](#9-health-and-readiness) |
| **Infrastructure provisioning vs application deployment** | *Provisioning* creates the cloud resources (App Service Plan, Web Apps, SQL server). *Deployment* puts application code onto those resources. Phase 7 provisions, Phase 8 deploys |

## 2. GitHub Actions workflow

File: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)

| Setting | Value | Why |
|---|---|---|
| Triggers | Push to `main` or `develop`; pull requests targeting `main` or `develop`; manual (`workflow_dispatch`) | Checks every change that reaches a shared branch |
| Runner | `ubuntu-latest` (GitHub-hosted) | Free for this use; matches the Linux App Service platform |
| Python | 3.13 | Same as local development |
| Permissions | `contents: read` | Least privilege: no job writes to the repository or needs any other scope |
| Concurrency | One run per branch or pull request; a newer run cancels the older one | Saves runner time; only the latest commit matters |
| Credentials | None. `persist-credentials: false` on checkout | Nothing in CI can deploy or reach Azure |
| Caching | `actions/setup-python` pip cache keyed on the requirement files | Faster installs; the cache changes when a requirements file changes |
| Actions | `actions/checkout@v7`, `actions/setup-python@v7` (official, latest major versions, Node 24 runtime, checked 2026-12-03) | Trusted, maintained actions only |

| Job | Steps | Fails when |
|---|---|---|
| `quality`: Lint, format and design-system sync | `ruff check`, `ruff format --check`, `sync_design_tokens.py --check` | Lint error, unformatted file, or an app's design CSS differs from `design-system/` |
| `unit-tests` (matrix: `information-app`, `registration-app`) | Install that app's `requirements.txt` + dev tools; `pytest` in the app folder | Any unit test fails. Each app runs in its own job, because both have modules named `app`, `config` and `content`. The app installs only its own runtime dependencies, so a missing dependency would fail here |
| `dependency-audit` | `pip-audit --strict` on each requirements file | A known vulnerability, a package that cannot be audited, or the vulnerability service is unreachable |
| `integration` (after `quality` and `unit-tests`) | Build and verify both deployment packages; tooling tests; gunicorn integration tests | A package is incomplete or contains forbidden files, or the apps misbehave under gunicorn |

**Verified on GitHub:** the first run, for pull request #3 ([run 47264547741](../../../actions/runs/47264547741)),
passed every job on `ubuntu-latest` with Python 3.13.18: unit tests 25 and 133 passed, 51
files lint- and format-clean, design system in sync, pip-audit found no known
vulnerabilities in any of the three requirements files, both packages built and verified,
16 tooling and 17 gunicorn integration tests passed. Before that, every job's install and
command sequence had been replayed locally in fresh Python 3.13 virtual environments. The
README CI badge was added only after this successful run.

## 3. Running the checks locally

From the repository root, with the virtual environment active:

```bash
(cd information-app && pytest)                        # unit tests: informational app
(cd registration-app && pytest)                       # unit tests: registration app
pytest tests/tools                                    # packaging and inspection scripts
pytest tests/integration                              # gunicorn + HTTP integration tests
ruff check . && ruff format --check .
python scripts/sync_design_tokens.py --check
python scripts/package_app.py --output build          # build/ is git-ignored
pip-audit --strict -r information-app/requirements.txt
pip-audit --strict -r registration-app/requirements.txt
pip-audit --strict -r requirements-dev.txt
```

## 4. Gunicorn: production server

Each app exposes a module-level WSGI object, `app = create_app()`, in `app.py`. Gunicorn
loads it as **`app:app`** (module `app`, object `app`), run from the app's own folder.

**Local (loopback only):**

```bash
cd information-app && gunicorn --bind 127.0.0.1:5050 app:app

cd registration-app && APP_ENV=production SECRET_KEY=<64 hex characters> \
  DATABASE_URL=sqlite:////absolute/path/registrations.db \
  gunicorn --bind 127.0.0.1:5001 --workers 2 app:app
```

The registration app in production mode needs a database with the schema already
applied (`database/sqlite-schema.sql` locally). For everyday development, keep using
`flask run`. Without `SECRET_KEY`, development mode generates a random key **per
process**, so do not run development mode with several gunicorn workers.

**Azure App Service (planned, verify in Phase 8):** App Service for Linux runs Python
apps in a container and sends traffic to the port the app listens on (8000 by default).
The local ports 5050 and 5001 do **not** apply there.

| Web App | Startup command (proposed) |
|---|---|
| Informational | `gunicorn --bind=0.0.0.0:8000 --timeout 600 app:app` |
| Registration | `gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 app:app` |

When no startup command is set, App Service detects `app.py` and starts gunicorn with
`app:app` itself. Setting the command explicitly makes the behaviour visible and
reviewable. Worker count should be confirmed against the chosen App Service Plan size.

**Verified locally under gunicorn (2026-12-03):**

| Check | Information app | Registration app |
|---|---|---|
| Startup, factory loaded as `app:app` | ✅ | ✅ (production config, 2 workers) |
| `GET /`, templates render | ✅ | ✅ |
| `GET /health` → 200 JSON | ✅ | ✅ |
| CSS and JavaScript served with correct content types | ✅ | ✅ |
| URL settings applied (`REGISTRATION_APP_URL`, `INFORMATION_APP_URL`) | ✅ | ✅ |
| Unsafe URL setting → refuses to start | ✅ | ✅ |
| Generic 404 and error pages, no tracebacks | ✅ | ✅ |
| Debug off, even with `FLASK_DEBUG=1` | ✅ | ✅ |
| Graceful shutdown on SIGTERM (exit code 0, "Shutting down: Master") | ✅ | ✅ |
| Runs with only its own `requirements.txt` installed | ✅ | ✅ |
| Production: missing or short `SECRET_KEY`, missing `DATABASE_URL` → refuses to start, no SQLite fallback | n/a | ✅ |
| Production: no tables created; save fails with a generic 503 | n/a | ✅ |

## 5. HTTP integration tests

Location: `tests/integration/` (run with `pytest tests/integration`). They use only the
standard library (`subprocess`, `http.client`, `sqlite3`); no browser framework.

- Both deployment packages are built and verified first; every server runs **from its
  package**, which proves each app works without the rest of the repository.
- Servers bind to `127.0.0.1` on free ports; databases are temporary files. The
  development database is never touched.
- Startup waits by polling `/health` with a 30-second deadline (no fixed sleeps);
  requests time out after 5 seconds; servers are always stopped with SIGTERM, and killed
  only if they do not stop within 15 seconds.
- The registration app runs with **`APP_ENV=production`** and two workers. Its schema is
  applied by script first, as it will be on Azure.

**Workflow covered** (`test_gunicorn_workflow.py`): both health endpoints → informational
homepage → registration links point to the configured URL → registration form → session
cookie (`Secure`, `HttpOnly`, `SameSite=Lax`) and CSRF token → synthetic registration →
303 to `/confirmation` → reference matches the stored row (SQLite query) → the same form
sent again leads to the original confirmation without a new record → three refreshes
add no record → return link to the informational site → another session cannot see the
confirmation → logs contain no personal data. A concurrency test sends 4 copies of one form
simultaneously and checks that every request ends safely (see the limitation in
[security.md](security.md#duplicate-submission-protection-and-confirmation-lifetime)). Also
server-side validation without a
browser and generic error pages.

**Configuration covered** (`test_gunicorn_config.py`): unsafe production settings stop
startup; production does not create tables; `FLASK_DEBUG` is ignored; graceful shutdown.

Production session cookies are `Secure`. On Azure, HTTPS ends at the App Service front end
and the app receives plain HTTP, so the test client sends the cookie back over HTTP to
`127.0.0.1`, as that front end does.

## 6. Independent deployment packages

`scripts/package_app.py` copies what an app needs at runtime into `<output>/<app>/` (and
`<app>.zip` with `--zip`), then verifies it.

| Included | Excluded (and rejected if found) |
|---|---|
| Top-level `*.py` modules (except `conftest.py`) | `tests/`, `conftest.py` |
| `requirements.txt` | `instance/`, `*.db`, `*.sqlite*` |
| `templates/` | `.env`, `.env.*`, `*.pem`, `*.key`, `*.pfx` |
| `static/` (CSS incl. synced `tokens.css` and `components.css`, JS, favicon) | `__pycache__/`, `*.pyc`, `.DS_Store`, `.gitkeep` |
| | `.venv/`, `.git/`, documentation, evidence |

Verification also checks that `tokens.css` and `components.css` are identical to
`design-system/`. Results (2026-12-03): informational app 18 files (47 KB), registration
app 21 files (87 KB).

**Deployment root of each Web App:** the *contents* of the app folder, with `app.py` and
`requirements.txt` at the top level (the zip is built that way). The informational Web App
receives only `information-app/`; the registration Web App receives only
`registration-app/`. Neither needs `design-system/`, `database/` or the other app at
runtime.

## 7. Dependency vulnerability scanning

**What pip-audit checks:** it resolves each requirements file to concrete package versions
(including dependencies of dependencies) and looks them up in the Python Packaging
Advisory Database (served by PyPI) for publicly known vulnerabilities (CVE/GHSA/PYSEC
identifiers).

**How it differs from Pytest and Ruff:** Pytest checks that *our code behaves correctly*.
Ruff checks *our code's style and common mistakes* (including some security patterns).
pip-audit checks *other people's code that we install*: it does not read our code at all.

**How findings are reported:** for each vulnerable package, pip-audit prints the package,
installed version, vulnerability ID and the first fixed version, then exits with code 1, so
the CI job fails. `--strict` also fails when any requirement cannot be audited.

**When the vulnerability service cannot be reached:** pip-audit exits with an error (code
1) and the CI job fails. It is never treated as a clean result. Tested locally by routing
traffic to an unreachable proxy (exit code 1).

**Policy:** known vulnerabilities are not ignored. A fix that needs a new major version is
reported for review first (the requirement files have upper bounds, so major versions are
never installed automatically).

**Results (2026-12-03, pip-audit 2.10.1):** no known vulnerabilities in any of the three
requirements files.

## 8. Configuration matrix

Only settings the code actually reads are listed. Values marked *secret* must never be
committed; everything in `.env.example` is a non-secret example.

| Setting | App | Local development | Automated tests | Azure (planned) |
|---|---|---|---|---|
| `APP_ENV` | Registration | `development` (default) | `testing` (forced by `conftest.py`); integration tests use `production` | `production` (**required**, otherwise development mode runs) |
| `SECRET_KEY` *(secret)* | Registration | Optional; random per process when unset | Random per run | **Required**, 32+ characters, random; app setting (Key Vault reference possible later) |
| `DATABASE_URL` *(secret on Azure)* | Registration | Optional; SQLite in `registration-app/instance/` | Temporary SQLite file per test | **Required**: Azure SQL via `mssql+pyodbc`, managed identity (Phase 5) |
| `INFORMATION_APP_URL` | Registration | `http://127.0.0.1:5050` (default) | Default or temporary local URL | `https://` address of the informational Web App |
| `REGISTRATION_APP_URL` | Informational | `http://127.0.0.1:5001` (default) | Default or temporary local URL | `https://` address of the registration Web App |
| `FLASK_DEBUG` | Both | Optional `1` with `flask run` only | Not set | **Not set**; ignored by the app factories anyway |
| Debug mode | Both | Off unless `flask run` with `FLASK_DEBUG=1` | Off | Off (forced in code) |
| Session cookie | Registration | `HttpOnly`, `SameSite=Lax` | Same | Also `Secure` (production config) |
| Logging | Both | Flask logger and server output to the terminal | Captured by Pytest | gunicorn output (stdout/stderr) to App Service log stream; no app setting |
| Table creation | Registration | Automatic on first start | Automatic (temporary databases) | Off; schema applied by script |

**Fail-safe behaviour (tested):** in production the registration app refuses to start
without `SECRET_KEY`, with a key shorter than 32 characters, without `DATABASE_URL`, or with
an `INFORMATION_APP_URL` that is not an absolute `http(s)` URL. The informational app
refuses an invalid `REGISTRATION_APP_URL`. Error messages appear in the server log, never in
HTTP responses.

**How Azure supplies settings:** App Service *application settings* are injected into the
app as environment variables when the container starts, so the code reads them exactly as
it reads local variables. They are configured per Web App (portal or Azure CLI) in Phase 8;
the apps never read `.env` files. No settings or secrets have been created.

## 9. Health and readiness

Both apps expose `GET /health`, returning `200` and `{"status":"ok"}`. Verified: correct
status and JSON content type under gunicorn, no configuration, versions or credentials in
the response, reachable without a session or CSRF token.

| Check | Question it answers | This project |
|---|---|---|
| **Liveness** | Is the process up and answering HTTP? | `/health` on both apps |
| **Readiness** | Can the app serve its real workload now? | Not separate yet. For the informational app, liveness is enough (no dependencies) |
| **Dependency health** | Are required services, such as the database, available? | Not checked. A 200 from `/health` does **not** prove Azure SQL connectivity |

**Recommendation:** add `GET /health/ready` to the registration app, running `SELECT 1`
through SQLAlchemy and returning `503` with a generic body if it fails. Implement it in
Phase 5, together with the Azure SQL connection, and decide in Phase 8 which path the App
Service health check uses. Keep `/health` dependency-free, so that a database outage does
not make App Service restart healthy instances.

## 10. SQLite inspection utility

`scripts/inspect_sqlite.py` opens the database with SQLite's read-only URI mode
(`mode=ro`): it cannot change data and never creates a missing file.

```bash
python scripts/inspect_sqlite.py                    # default: registration-app/instance/registrations.db
python scripts/inspect_sqlite.py --recent 5         # also the 5 latest references and timestamps
python scripts/inspect_sqlite.py --db path/to/other.db
```

Output: tables, the `registrations` columns (type, `NOT NULL`, `UNIQUE`), the number of
registrations and, with `--recent`, references and timestamps only. Names and email
addresses are never printed. A missing file gives exit code 1 and a message. Tests:
`tests/tools/test_inspect_sqlite.py`.

## 11. Production limitations review

| Item | Priority | Decision |
|---|---|---|
| `FLASK_DEBUG=1` would enable debug mode under gunicorn | Deployment blocker | **Fixed in Phase 4**: both app factories force debug off |
| Repeated form submissions create a second record | Optional | **Implemented (approved)**: one-time submission token, consumed only after a commit. Simultaneous in-flight copies are not covered; see [security.md](security.md#duplicate-submission-protection-and-confirmation-lifetime) |
| Confirmation visible for the whole browser session | Optional | **Implemented (approved)**: 30-minute lifetime enforced on the server from a signed save time |
| Malformed (non-ASCII) CSRF or submission token caused HTTP 500 | Bug | **Fixed**: tokens are compared as bytes; 400/409 returned (regression tests) |
| Rate limiting | Before public use | Deferred: App Service or front-door level in Phase 8–9; no distributed rate limiter in the app |
| HSTS | Phase 8 | Deferred until HTTPS is live on App Service ("HTTPS Only" setting plus an HSTS header). Sending it now from local HTTP has no benefit |
| `ProxyFix` / forwarded headers | Phase 8 | Not needed today: redirects and links are relative. Re-check if absolute URLs are generated |
| Access logs contain client IP addresses | Phase 9 | Document retention for App Service logs |
| Cross-browser testing | Phase 10 | Chrome only so far; Safari, Firefox and real devices pending |
| Accessibility testing | Phase 10 | Screen readers, real 200 % zoom, axe/Lighthouse pending; WCAG conformance not claimed |
| Azure SQL portability | Phase 5 | See the checklist below |

## 12. Phase 5 readiness checklist

| Item | Requirement | Status |
|---|---|---|
| `pyodbc` | Add to `registration-app/requirements.txt` | Pending (commented out) |
| Microsoft ODBC Driver 18 | Included in the App Service Linux Python image (confirm on the chosen runtime). Local installation is a system-level change: **not done**, needs approval | Pending |
| SQLAlchemy SQL Server dialect | `mssql+pyodbc` (built into SQLAlchemy; no extra package) | Ready |
| Connection configuration | `DATABASE_URL` with a URL-encoded `odbc_connect` string; `Encrypt=yes`, `TrustServerCertificate=no`, port 1433 | Draft in `.env.example` |
| Managed identity authentication | `Authentication=ActiveDirectoryMsi` in the ODBC string, or an access token supplied through SQLAlchemy connect events; choose and test on App Service | Pending |
| Schema initialization | Apply `database/azure-sql-schema.sql` once as the Entra admin; production never runs DDL | Ready (script; not executed) |
| Least privilege | `CREATE USER [<web app name>] FROM EXTERNAL PROVIDER`; `db_datareader` + `db_datawriter` only | Ready (commented in the script) |
| Unicode types | Model uses `Unicode` → `NVARCHAR`; tested at DDL level | Ready |
| UTC timestamps | App writes UTC; Azure SQL column `DATETIMEOFFSET` | Ready; verify round trip on Azure SQL |
| Connection encryption | TLS required (`Encrypt=yes`) | Pending (part of the connection string) |
| Network access | Allow only the App Service outbound addresses or a private endpoint; no "allow all" rule | Pending (Phase 7) |
| Readiness endpoint | `/health/ready` with `SELECT 1` | Recommended for Phase 5 |
| Duplicate submissions at the database level | Optional `submission_token` column with a UNIQUE constraint, so simultaneous copies of one form cannot both be saved. Add before the Azure SQL schema is applied; the local SQLite file then needs re-creating or an `ALTER TABLE` (needs approval, as it changes the dev database) | Recommended |
| Connection resilience | `pool_pre_ping` already on for non-SQLite URLs; add retry for transient Azure SQL errors if needed | Partly ready |
| Local test strategy | Unit tests stay on SQLite; live Azure SQL tests are manual (A-02 to A-05) | Planned |
