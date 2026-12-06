# CI and Deployment Readiness (Phase 4)

> **Status:** implemented, verified locally and passing on GitHub Actions (first run
> 2026-12-04 UTC, all five jobs successful). Azure resources were later provisioned by the
> owner in Canada East; their verification is tracked in the deployment guide and the testing
> checklist, not here.
>
> **Phase 5 preparation (local, not yet in CI on GitHub):** Azure SQL connection settings,
> `pyodbc`, database-level duplicate protection, `/health/ready` and named ZIP archives were
> added. Sections 4, 6, 8, 9, 11 and 12 are updated accordingly; the step-by-step Azure
> runbook is [deployment-guide.md](deployment-guide.md).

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
12. [Azure SQL readiness checklist](#12-azure-sql-readiness-checklist)

## 1. Key concepts

| Concept | Meaning in this project |
|---|---|
| **Continuous Integration (CI)** | Every push and pull request is checked automatically (lint, tests, security scan), so problems are found before code is merged |
| **Continuous Delivery vs Continuous Deployment (CD)** | *Delivery*: every change that passes CI is ready to release, but a person decides when to deploy. *Deployment*: every passing change is released automatically. This project does **neither**: CI only builds and tests. Deployment is a manual, reviewed ZIP deployment (Phases 5 and 6) |
| **GitHub Actions** | GitHub's built-in automation service. Workflows are YAML files in `.github/workflows/` |
| **Workflow, runner, job, step** | A *workflow* (`ci.yml`) is started by *triggers* (push, pull request, manual). It contains *jobs*; each job runs on a fresh virtual machine called a *runner* (here GitHub-hosted Ubuntu). A job is a list of *steps*: either an action (`actions/checkout`) or a shell command |
| **WSGI** | The Python standard interface between web servers and web apps. A Flask `app` object is a WSGI application |
| **Gunicorn** | A production WSGI server. It starts several worker processes, each running the Flask app, and handles signals for clean restarts. Flask's built-in server is for development only |
| **Integration testing** | Testing parts together through their real interfaces. Here: real gunicorn processes, real HTTP requests, a real SQLite file, instead of Flask's in-process test client |
| **Deployment artifact** | The exact set of files that gets deployed. Here: one package per app, built by `scripts/package_app.py` |
| **Dependency vulnerability scanning** | Comparing the third-party packages the apps depend on with a database of publicly known security vulnerabilities |
| **Liveness vs readiness** | *Liveness*: is the process up and answering? *Readiness*: can it do its real work (for example, reach the database)? See [section 9](#9-health-and-readiness) |
| **Infrastructure provisioning vs application deployment** | *Provisioning* creates the cloud resources (App Service Plan, Web Apps, SQL server). *Deployment* puts application code onto those resources. Here both are manual: Azure portal or CLI, then `az webapp deploy` (Phases 5 and 6) |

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

**Azure App Service (planned, verify in Phases 5 and 6):** App Service for Linux runs
Python apps in a container and sends traffic to gunicorn's default port 8000. The local
ports 5050 and 5001 do **not** apply there.

| Web App | Startup command (proposed; Microsoft's default for Flask plus workers) |
|---|---|
| Informational | `gunicorn --bind=0.0.0.0 --timeout 600 app:app` |
| Registration | `gunicorn --bind=0.0.0.0 --timeout 600 --workers 2 app:app` |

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
| Production: missing or short `SECRET_KEY`, no database setting → refuses to start, no SQLite fallback | n/a | ✅ |
| With `WEBSITE_SITE_NAME` set (as on App Service): `http://` or missing link setting, or SQLite → refuses to start | ✅ | ✅ |
| `/health/ready`: 200 with a reachable database, 503 with a generic body when unreachable | n/a | ✅ |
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
confirmation → logs contain no personal data. A concurrency test sends 6 copies of one form
simultaneously to two gunicorn workers and checks that exactly one record is stored and
every copy leads to the same confirmation (database UNIQUE submission key, see
[security.md](security.md#duplicate-submission-protection-and-confirmation-lifetime)). Also
server-side validation without a
browser and generic error pages.

**Configuration covered** (`test_gunicorn_config.py`): unsafe production settings stop
startup; production does not create tables; `FLASK_DEBUG` is ignored; graceful shutdown.

Production session cookies are `Secure`. On Azure, HTTPS ends at the App Service front end
and the app receives plain HTTP, so the test client sends the cookie back over HTTP to
`127.0.0.1`, as that front end does.

## 6. Independent deployment packages

`scripts/package_app.py` copies what an app needs at runtime into `<output>/<app>/` and,
with `--zip`, writes the deployment archive (`build/wit-information.zip`,
`build/wit-registration.zip`), then verifies both: required files, no forbidden files,
files at the archive root (no parent folder) and archive contents identical to the
package folder. Archives are reproducible (sorted entries, fixed timestamps), so the
printed SHA-256 identifies exactly what was deployed.

| Included | Excluded (and rejected if found) |
|---|---|
| Top-level `*.py` modules (except `conftest.py`) | `tests/`, `conftest.py` |
| `requirements.txt` | `instance/`, `*.db`, `*.sqlite*` |
| `templates/` | `.env`, `.env.*`, `*.pem`, `*.key`, `*.pfx` |
| `static/` (CSS incl. synced `tokens.css` and `components.css`, JS, favicon) | `__pycache__/`, `*.pyc`, `.DS_Store`, `.gitkeep` |
| | `.venv/`, `.git/`, `*.log`, `*.zip`, `*.backup-*`, documentation, evidence |

Verification also checks that `tokens.css` and `components.css` are identical to
`design-system/`. Results (Phase 5 preparation): see the README's latest verified results
for the archive sizes and SHA-256 hashes.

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
| `DATABASE_URL` | Registration | Optional; SQLite in `registration-app/instance/` | Temporary SQLite file per test | **Not set** (SQLite is refused on App Service) |
| `AZURE_SQL_SERVER` | Registration | Not set | Not set (unit tests use a stand-in driver) | `<server>.database.windows.net` (**required** with the next row) |
| `AZURE_SQL_DATABASE` | Registration | Not set | Not set | Database name |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | Both | Not used | Not used | `true` (ZIP deploy installs `requirements.txt` only with it) |
| `WEBSITE_SITE_NAME` | Both | Not set | Set by some tests | Set **by App Service**; switches on the Azure-only safety checks |
| `INFORMATION_APP_URL` | Registration | `http://127.0.0.1:5050` (default) | Default or temporary local URL | `https://` address of the informational Web App (**required**, `https://` enforced) |
| `REGISTRATION_APP_URL` | Informational | `http://127.0.0.1:5001` (default) | Default or temporary local URL | `https://` address of the registration Web App (**required**, `https://` enforced) |
| `FLASK_DEBUG` | Both | Optional `1` with `flask run` only | Not set | **Not set**; ignored by the app factories anyway |
| Debug mode | Both | Off unless `flask run` with `FLASK_DEBUG=1` | Off | Off (forced in code) |
| Session cookie | Registration | `HttpOnly`, `SameSite=Lax` | Same | Also `Secure` (production config) |
| Logging | Both | Flask logger and server output to the terminal | Captured by Pytest | gunicorn output (stdout/stderr) to App Service log stream; no app setting |
| Table creation | Registration | Automatic on first start | Automatic (temporary databases) | Off; schema applied by script |

**Fail-safe behaviour (tested):** in production the registration app refuses to start
without `SECRET_KEY`, with a key shorter than 32 characters, without a database setting,
with both `DATABASE_URL` and the Azure SQL settings, with only one of the two Azure SQL
settings, with a server name that is not `*.database.windows.net`, or with an
`INFORMATION_APP_URL` that is not an absolute `http(s)` URL. On App Service it also refuses
SQLite and any link setting that is missing or not `https://`; the informational app
applies the same rule to `REGISTRATION_APP_URL`. Error messages appear in the server log,
never in HTTP responses.

**How Azure supplies settings:** App Service *application settings* are injected into the
app as environment variables when the container starts, so the code reads them exactly as
it reads local variables. They are configured per Web App (portal or Azure CLI) in Phases 5 and 6;
the apps never read `.env` files. No settings or secrets have been created.

## 9. Health and readiness

| Endpoint | App | Question it answers | Response |
|---|---|---|---|
| `GET /health` | Both | **Liveness**: is the process up and answering HTTP? No database access | `200 {"status":"ok"}` |
| `GET /health/ready` | Registration (added in Phase 5 preparation) | **Readiness**: does the database accept a connection and a query (`SELECT 1`)? | `200 {"status":"ready"}` or `503 {"status":"unavailable"}` |

The informational app has no dependencies, so liveness is all it needs.

**What `/health/ready` proves, and what it does not.** `SELECT 1` succeeding means that the
driver loaded, the network path and firewall allow the connection, the managed identity
signed in and the database is online. It does **not** check that the schema was applied,
that the app may insert rows or that a registration can be saved; a synthetic registration
does that (deployment guide step 5.14). It writes nothing.

**Behaviour (tested):** the connection is returned to the pool after success and after
failure. Failures log only the exception type and, for ODBC errors, the SQLSTATE (for
example `Readiness check failed (OperationalError, SQLSTATE HYT00).`). The response body
never contains database names, connection details, credentials or error text. Timeouts:
30 s sign-in and 30 s query on Azure SQL, 10 s pool wait, 10 s SQLite busy wait.

**App Service Health check path: `/health`**, not `/health/ready`. A database outage would
otherwise make App Service treat healthy web servers as failed and try to replace them.
`/health/ready` is checked by hand after each deployment and when diagnosing.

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
| Repeated form submissions create a second record | Optional | **Implemented (approved)**: one-time submission token, consumed only after a commit (Phase 4), plus a UNIQUE `submission_key` in the database (Phase 5 preparation), which also stops simultaneous in-flight copies; see [security.md](security.md#duplicate-submission-protection-and-confirmation-lifetime) |
| Confirmation visible for the whole browser session | Optional | **Implemented (approved)**: 30-minute lifetime enforced on the server from a signed save time |
| Malformed (non-ASCII) CSRF or submission token caused HTTP 500 | Bug | **Fixed**: tokens are compared as bytes; 400/409 returned (regression tests) |
| Rate limiting | Before public use | Deferred: App Service or front-door level in Phase 9; no distributed rate limiter in the app |
| HSTS | Phase 9 | Deferred until HTTPS is live on App Service ("HTTPS Only" setting plus an HSTS header). Sending it now from local HTTP has no benefit |
| `ProxyFix` / forwarded headers | Reviewed (Phase 5 preparation) | Not needed: App Service ends TLS at its front end and forwards plain HTTP, but redirects are relative (`Location: /confirmation`), links come from the `https://` settings and the `Secure` cookie flag does not depend on the request scheme |
| Access logs contain client IP addresses | Phase 9 | Document retention for App Service logs |
| Cross-browser testing | Phase 8 | Chrome only so far; Safari, Firefox and real devices pending |
| Accessibility testing | Phase 8 | Screen readers, real 200 % zoom, axe/Lighthouse pending; WCAG conformance not claimed |
| Azure SQL portability | Phases 5–6 | See the checklist below |

## 12. Azure SQL readiness checklist

Status after the Phase 5 local preparation. "Prepared" means implemented and tested locally;
nothing here has been run against Azure.

| Item | Requirement | Status |
|---|---|---|
| `pyodbc` | In `registration-app/requirements.txt` (`pyodbc>=5.2,<6`); Linux wheels exist for Python 3.13, so App Service needs no compiler | Prepared. Installs locally, but cannot load on this Mac without unixODBC (not installed, by decision). Imported only when Azure SQL is configured, so SQLite development and CI are unaffected |
| Microsoft ODBC Driver 18 and unixODBC | Must be present in the App Service Python image | **Unverified**: Microsoft's App Service documentation does not state it. Check with the read-only commands in [deployment-guide.md](deployment-guide.md) step 5.10; alternatives in section 6 there |
| SQLAlchemy SQL Server dialect | `mssql+pyodbc` (built into SQLAlchemy) | Prepared |
| Connection configuration | Built in code from `AZURE_SQL_SERVER` and `AZURE_SQL_DATABASE`; strict input checks; no URL encoding by hand | Prepared (tested with a stand-in driver) |
| Managed identity | `Authentication=ActiveDirectoryMsi`, system-assigned, no user ID or secret | Prepared; sign-in unverified |
| Encryption | `Encrypt=yes`, `TrustServerCertificate=no`; server minimum TLS 1.2 | Prepared |
| Schema initialization | `database/azure-sql-schema.sql` once, as the Entra admin; production never runs DDL | Prepared (not executed) |
| Least privilege | `database/azure-sql-app-user.sql`: contained user from the managed identity, `SELECT, INSERT` on `dbo.registrations` only (no `db_datawriter`, so no UPDATE or DELETE) | Prepared (not executed) |
| Unicode types | `NVARCHAR` for text; tested at DDL level | Prepared; round trip unverified on Azure SQL |
| UTC timestamps | App writes UTC; `DATETIMEOFFSET` | Prepared; verify `+00:00` on Azure SQL |
| Duplicate submissions | UNIQUE `submission_key` in both schemas and the model; concurrency tested on SQLite | Prepared; SQL Server raises the same IntegrityError for UNIQUE violations, verify with the double-click test |
| Readiness endpoint | `/health/ready` with `SELECT 1` | Prepared |
| Connection resilience | `pool_pre_ping`, 30-minute recycle, timeouts | Prepared; transient errors fail with a generic 503 and can be retried by the user |
| Network access | App outbound IPs only; temporary admin IP removed | Planned (runbook step 5.3) |
| Local test strategy | Unit and integration tests stay on SQLite; Azure SQL checks are manual (A-02 to A-05) | In place |
