# WIT Cloud Transformation: Web Applications, Database and VM Templates

[![CI](../../actions/workflows/ci.yml/badge.svg?branch=develop)](../../actions/workflows/ci.yml?query=branch%3Adevelop)

An academic cloud infrastructure project for the **Western Institute of Technology (WIT)**,
a fictional polytechnic college. This repository holds two independently deployable Flask
web applications, the registration database design and, in later phases, Azure
infrastructure automation for instructor virtual machines.

> **Status: Phases 1–4 complete; Phase 5 local release preparation complete. Azure
> resources for Phases 5 and 6 provisioned in Canada East; their functional verification is
> not yet recorded here. Phase 7 instructor VM templates validated locally.**
> Both websites run locally, store registrations in SQLite and are tested under the
> production server (gunicorn); GitHub Actions CI verifies every push and pull request to
> `main` and `develop`. Azure SQL support, ZIP deployment packages and a step-by-step Azure
> runbook are **prepared and tested locally**. **Azure (read-only inventory, 2026-12-06):**
> `rg-wit-academic` with App Service Plan `asp-wit-web` (**B1**), the web apps `app-wit-information-ll26` and `app-wit-registration-ll26` (running, HTTPS only, Python 3.13), SQL server `sql-wit-registration-ll26` and the serverless database `sqldb-wit-registration` (free offer, AutoPause), plus the empty `rg-wit-instructor`. Azure test results (A-00 to A-05e) are not yet recorded, so nothing on Azure is
> described as verified. Everything described as *planned* below has not been built,
> and Azure SQL connectivity has not been verified.

## Contents

- [Project overview](#project-overview)
- [Project objectives](#project-objectives)
- [Current implementation status](#current-implementation-status)
- [Application features](#application-features)
- [Architecture](#architecture)
- [Technology stack](#technology-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Database](#database)
- [Security](#security)
- [Testing](#testing)
- [Development roadmap](#development-roadmap)
- [Screenshots](#screenshots)
- [Limitations and future improvements](#limitations-and-future-improvements)
- [Academic and portfolio context](#academic-and-portfolio-context)
- [Documentation](#documentation)

## Project overview

WIT is a fictional college with a main campus and data centre in Calgary and branch
campuses in Edmonton and Lethbridge. A four-person group project designs WIT's move to a
hybrid Azure environment. **This repository is my individual implementation workstream
within that group project:** the public websites, the registration database and the
instructor VM templates, with their security, testing and documentation.

## Project objectives

- Build **two independently deployable web applications**: an informational website and
  a student registration website
- Store registrations in a **relational database** through an ORM, with server-side
  validation and safe transactions
- Deploy both apps to **Azure App Service** *(planned)*
- Move registration storage to **Azure SQL Database** with a managed identity *(planned)*
- Automate **instructor VMs** (Windows Server 2019 and Ubuntu Server 22.04 LTS) with
  ARM templates, Template Specs, RBAC and Azure Policy *(planned)*
- Apply **security, testing and cloud cost management** throughout

## Current implementation status

| Component | Status |
|---|---|
| Informational website | ✅ Implemented and verified locally |
| Student registration website | ✅ Implemented and verified locally |
| Local SQLite persistence | ✅ Implemented and verified locally |
| Shared design system (tokens and components) | ✅ Implemented and verified locally |
| Automated tests, Ruff lint and format checks | ✅ Implemented and run locally |
| Gunicorn production server and HTTP integration tests | ✅ Implemented and verified locally |
| Dependency vulnerability scanning (pip-audit) | ✅ Implemented, run locally and in CI |
| GitHub Actions CI workflow | ✅ Implemented and passing on GitHub-hosted runners (Phase 4) |
| Database-level duplicate protection (UNIQUE submission key) | ✅ Implemented and verified locally (Phase 5 preparation) |
| Database readiness endpoint (`/health/ready`) | ✅ Implemented and verified locally |
| ZIP deployment archives (`build/wit-information.zip`, `build/wit-registration.zip`) | ✅ Prepared and verified locally (reproducible, SHA-256 recorded) |
| Production configuration (secure cookies, required secrets, no table creation, debug off, Azure-only safety checks) | 🟡 Implemented, awaiting cloud verification |
| Azure SQL connection (pyodbc, ODBC Driver 18, managed identity, encryption) | 🟡 Prepared in code and tested with a stand-in driver; **not verified against Azure** |
| Azure SQL schema and least-privilege permission scripts | 🟡 Prepared, not executed (checked at DDL level only) |
| Azure deployment runbook (Phases 5 and 6) | 🟡 Prepared, not executed |
| Information website on Azure App Service | 🟡 Provisioned (`app-wit-information-ll26`, B1 plan, Canada East); verification not yet recorded |
| Azure SQL and registration website on Azure | 🟡 Provisioned (`app-wit-registration-ll26`, `sqldb-wit-registration` free offer); verification not yet recorded |
| Instructor VM templates (Windows Server 2019, Ubuntu 22.04 LTS; shared `snet-instructor` in `vnet-wit-main`, no public IP, SSH keys only for Ubuntu) | 🟡 Prepared and validated locally (Phase 7); not published or deployed |
| RBAC, Azure Policy, backup and recovery | ⏳ Planned (Phase 9) |
| Email delivery, admin interface, user authentication, rate limiting | ❌ Not implemented (out of scope so far) |

## Application features

### Informational website

- Responsive single-page site: hero, About, Campuses, Schools, registration call-to-action
  and footer
- Section navigation with a collapsible mobile menu (Escape closes it; works without
  JavaScript) and highlighting of the section in view
- Campus and school content kept in one Python module, separate from the templates
- Registration links read from the `REGISTRATION_APP_URL` setting and validated at startup

### Student registration website

- Four-step form: personal information, campus, school and program, review and submit
- **Dynamic program selection:** choosing a school lists only that school's programs; if
  the school changes, an incompatible program is cleared and the user is told why.
  Without JavaScript, all programs are listed, grouped by school
- **Validation in two layers:** instant inline messages and an error summary in the
  browser, and authoritative server-side checks with the same wording (names, email
  format, allow-listed campus/school/program, school–program pairing, confirmation)
- **Database persistence** in a single transaction, with a unique registration reference
  such as `WIT-7KQ3M9XA`
- **Confirmation page** after a redirect (Post/Redirect/Get): refreshing does not submit
  again, and the page is only available to the browser session that submitted the form,
  for 30 minutes
- **Duplicate protection in two layers:** a one-time submission token, used up only after
  the database commit, so a form sent again (Back and submit, a second click) leads to the
  original confirmation; and a **UNIQUE submission key in the database**, so even copies
  of one form that arrive at the same moment create exactly one record. Corrections after
  validation errors and retries after database failures still work
- **Health endpoints:** `/health` (liveness, both apps) and `/health/ready` (registration:
  database connectivity with `SELECT 1`, generic 200/503 answer)
- Generic error pages, a live review of entered values, and protection against double
  clicks on the submit button

Both sites share one navy, white and teal design system, link to each other through
configurable URLs, and use responsive, mobile-first layouts.

## Architecture

### Current local architecture

Local development and all automated tests: **Flask → SQLAlchemy → SQLite**.

```mermaid
flowchart LR
    browser([Web browser])
    subgraph local [Local development machine]
        info["Informational website<br/>Flask · port 5050"]
        reg["Registration website<br/>Flask · port 5001"]
        orm["SQLAlchemy ORM"]
        db[("SQLite<br/>registration-app/instance/<br/>registrations.db")]
    end
    browser -->|HTTP| info
    browser -->|HTTP| reg
    info -. "link: REGISTRATION_APP_URL" .-> reg
    reg -. "link: INFORMATION_APP_URL" .-> info
    reg --> orm --> db
```

The apps share no code or files at runtime. Each has its own copy of the design-system
CSS, its own `requirements.txt` and its own tests.

### Azure architecture *(provisioned in Canada East; verification pending)*

Registration website on Azure: **Azure App Service → gunicorn → Flask → SQLAlchemy →
pyodbc → Microsoft ODBC Driver 18 → Azure SQL Database**. The informational website has
no database connection.

This is the proposed WIT production subscription architecture. The academic demonstration
deploys the same design to the author's personal Azure Pay-As-You-Go subscription, which
is used for the demonstration only and does not replace or change the proposed production
architecture.

```mermaid
flowchart LR
    users([Students and visitors])
    subgraph rg [Resource group rg-wit-academic · Canada East · PROVISIONED]
        subgraph plan [App Service Plan asp-wit-web · Linux · built-in Python 3.13]
            subgraph infoapp [Web app: informational website]
                ig["gunicorn"] --> iflask["Flask"]
            end
            subgraph regapp [Web app: registration website · system-assigned managed identity]
                rg1["gunicorn"] --> rflask["Flask"] --> rorm["SQLAlchemy<br/>mssql+pyodbc"] --> rodbc["pyodbc →<br/>ODBC Driver 18"]
            end
        end
        subgraph sql [Azure SQL logical server · Entra-only authentication]
            sqldb[("Azure SQL Database<br/>dbo.registrations")]
        end
    end
    users -->|HTTPS| infoapp
    users -->|HTTPS| regapp
    infoapp -. link .-> regapp
    rodbc -->|"TLS (Encrypt=yes, certificate validated)<br/>managed identity, no password"| sqldb
```

Each Web App receives only its own ZIP archive (built by `scripts/package_app.py`); App
Service installs its `requirements.txt` during deployment and supplies the configuration as
application settings. Whether the built-in Python image provides ODBC Driver 18 is **not
yet verified**: it is checked inside App Service before the registration app goes live
([deployment guide](documentation/deployment-guide.md)).

### Registration request and database workflow

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant B as Browser
    participant R as Registration app
    participant D as Database
    S->>B: Open the registration form
    B->>R: GET /
    R-->>B: Form with a CSRF token (stored in the signed session cookie)
    S->>B: Fill in the form and submit
    Note over B: JavaScript checks the fields first (convenience only)
    B->>R: POST /register
    R->>R: Check CSRF token and one-time submission token, then validate every field
    alt Form already saved (sent again)
        R-->>B: 303 to the original confirmation, nothing saved
    else Invalid input
        R-->>B: 400, form shown again with errors and the entered values
    else Valid input
        R->>D: BEGIN, INSERT registration (random reference, submission key = SHA-256 of the token)
        alt Saved
            D-->>R: COMMIT
            R-->>B: 303 redirect to /confirmation (reference kept in the session)
            B->>R: GET /confirmation
            R->>D: SELECT the registration for this session's reference
            R-->>B: Confirmation page with the reference (for 30 minutes)
        else Submission key already exists (a simultaneous copy of this form)
            D-->>R: Unique constraint error, ROLLBACK
            R->>D: SELECT the reference stored for this submission key
            R-->>B: 303 to the original confirmation, nothing saved
        else Reference already exists
            D-->>R: Unique constraint error, ROLLBACK
            Note over R,D: Retry with a new reference (up to 5 attempts)
        else Database error
            D-->>R: ROLLBACK
            R-->>B: 503, "not saved" message, nothing stored
        end
    end
```

More detail: [documentation/architecture.md](documentation/architecture.md).

## Technology stack

| Purpose | In use now | Planned |
|---|---|---|
| Frontend | HTML5, CSS3 (custom properties, grid, subgrid), vanilla JavaScript, Jinja2 templates | — |
| Backend | Python 3.13, Flask 3.1, gunicorn (verified locally) | gunicorn on App Service (built-in Python runtime) |
| Database | SQLite, SQLAlchemy 2 ORM | Azure SQL Database through SQLAlchemy's SQL Server dialect, `pyodbc` (in requirements) and Microsoft ODBC Driver 18 (provided by the host; to verify) |
| Cloud infrastructure | — | Azure App Service (Linux), Azure SQL, Azure Virtual Machines |
| Infrastructure as Code | — | ARM templates, Template Specs (Bicep as a possible later step) |
| Security | CSP and security headers, CSRF tokens, server-side validation, signed session cookies | Managed identity, Microsoft Entra authentication, RBAC, Azure Policy, HTTPS only |
| Testing | Pytest, Ruff (lint and format), design-system sync check, gunicorn integration tests | — |
| CI and supply chain | GitHub Actions workflow (CI only), pip-audit | Manual ZIP deployment with the Azure CLI; no automatic deployment |
| Development tools | Git, GitHub, Python virtual environment, Chrome DevTools | Azure portal, Azure CLI |

No frontend framework, CSS framework or Node.js build step is used.

## Repository structure

```
WIT-Cloud-Project/
├── information-app/      Informational website (independent Flask app)
│   ├── templates/        Page shell, partials, sections, Jinja macros
│   ├── static/           CSS (synced design system + page styles), JavaScript, favicon
│   └── tests/
├── registration-app/     Student registration website (independent Flask app)
│   ├── app.py            Routes, health endpoints and application factory
│   ├── database.py       Engine, Azure SQL connection (managed identity), readiness check
│   ├── forms.py          Server-side validation
│   ├── models.py         SQLAlchemy model
│   ├── services.py       Saving registrations once per form, generating references
│   ├── security.py       CSRF and submission tokens, security headers, URL validation
│   ├── templates/  static/  tests/
│   └── instance/         Local SQLite database (created on first run, git-ignored)
├── design-system/        Source of truth for shared CSS (tokens.css, components.css)
├── database/             SQLite and Azure SQL schema scripts, app permission script
├── tests/                Repository-level tests: gunicorn integration and tooling scripts
├── .github/workflows/    GitHub Actions CI (ci.yml)
├── infrastructure/templates/  Instructor VM ARM templates (Microsoft originals kept unmodified)
├── scripts/              Design sync, ZIP packaging, SQLite inspection and migration
├── documentation/        Architecture, design, security, testing, deployment, cost
├── evidence/             Sanitized evidence (raw captures stay local and git-ignored)
├── pyproject.toml        Ruff and Pytest settings
└── requirements-dev.txt  Development tools (Pytest, Ruff, pip-audit)
```

## Getting started

### Prerequisites

- Python 3.13
- Git
- macOS, Linux or Windows (commands below are for macOS/Linux shells)

### 1. Clone and create a virtual environment

```bash
git clone <repository-url> WIT-Cloud-Project
cd WIT-Cloud-Project
python3.13 -m venv .venv
source .venv/bin/activate
```

### 2. Install dependencies

```bash
pip install -r information-app/requirements.txt \
            -r registration-app/requirements.txt \
            -r requirements-dev.txt
```

### 3. Configure environment variables (optional locally)

The apps read settings from **environment variables**; they do not load `.env` files by
themselves. The defaults work for local development, so this step is optional.

| Variable | App | Local default |
|---|---|---|
| `REGISTRATION_APP_URL` | Informational | `http://127.0.0.1:5001` |
| `INFORMATION_APP_URL` | Registration | `http://127.0.0.1:5050` |
| `APP_ENV` | Registration | `development` (`testing` and `production` also exist) |
| `SECRET_KEY` | Registration | Random per server start when unset; **required** (32+ characters) in production |
| `DATABASE_URL` | Registration | SQLite in `registration-app/instance/` |
| `AZURE_SQL_SERVER`, `AZURE_SQL_DATABASE` | Registration | Not used locally; Azure SQL on App Service (see the [deployment guide](documentation/deployment-guide.md#3-settings-reference)) |

To use your own values, copy the template and load it into the current shell:

```bash
cp .env.example .env          # .env is git-ignored; never commit it
set -a; source .env; set +a
```

### 4. Database initialization

No manual step is needed for a new checkout. On first start, the registration app creates
`registration-app/instance/registrations.db` and its `registrations` table.

**Existing development database from before the Phase 5 preparation:** it lacks the new
`submission_key` column, and the app stops at startup with instructions. Either migrate it
(a backup is written first; try `--dry-run` first):

```bash
python scripts/migrate_sqlite_submission_key.py --db registration-app/instance/registrations.db --dry-run
python scripts/migrate_sqlite_submission_key.py --db registration-app/instance/registrations.db
```

or stop the app, move the old file out of `instance/` and let the app create a new, empty
one. The script prints no personal data and a second run changes nothing.

**Migration of the development database (2026-12-04, authorized):** the existing local
database (3 synthetic test records) was backed up, then migrated with this script.

| Check | Result |
|---|---|
| SHA-256 before | `71664f7d97702e9f8de60c6aac4c677486d19e4d51a370b617123060773b4d36` (3 records, `integrity_check` ok) |
| Temporary backups | Two were made before migrating: an explicit pre-migration copy and the script's own backup (both 3 records, `integrity_check` ok, git-ignored, never committed). After the migrated database was re-verified (3 records, unique keys, `integrity_check` ok, rows identical to the backup), **both backups were deleted on 2026-12-04** |
| SHA-256 after | `ddf8bd976cbf88efdc01cac678a5f45d1cd4a5555b62469822369d16eabdb381` |
| Records | 3, identical to the backup in every original column; each gets a `legacy-<reference>` key |
| Schema | `submission_key VARCHAR(64) NOT NULL` with a UNIQUE index (and UNIQUE `reference`); `integrity_check` ok |
| Second run | No-op, SHA-256 unchanged |
| App start (gunicorn, development config) | `/`, `/health`, `/health/ready` 200; database unchanged; no registration submitted |

The local SQLite records are not transferred to Azure SQL: the Azure database starts empty.

### 5. Start both applications

Open two terminals in the project root, with the virtual environment active in each:

```bash
# Terminal 1: informational website → http://127.0.0.1:5050
cd information-app && flask --app app run --port 5050
```

```bash
# Terminal 2: registration website → http://127.0.0.1:5001
cd registration-app && flask --app app run --port 5001
```

Stop each server with `Ctrl+C`. To run them under the production server instead, see
[Gunicorn](documentation/ci-deployment-readiness.md#4-gunicorn-production-server).

> **Why port 5050?** On macOS, the AirPlay Receiver service already listens on port 5000,
> Flask's default. The informational website therefore uses 5050.

## Database

- **Local:** SQLite, accessed only through the **SQLAlchemy ORM**, so every query is
  parameterized. The file is `registration-app/instance/registrations.db` and is
  git-ignored. Delete it to start again with an empty database.
- **Model:** one `registrations` table: `id`, unique `reference`, unique `submission_key`
  (SHA-256 of the form's one-time token), `first_name`, `last_name`, `email`, `campus`,
  `school`, `program` (codes, not labels) and `created_at` (UTC). Text columns are Unicode,
  which maps to `NVARCHAR` on SQL Server.
- **Planned Azure SQL:** a new, empty database (the local synthetic records are not
  migrated). The Microsoft Entra administrator applies `database/azure-sql-schema.sql`,
  then `database/azure-sql-app-user.sql`, which gives the web app's managed identity
  `SELECT` and `INSERT` on `dbo.registrations` only. The app builds an encrypted,
  certificate-validated, password-free connection from `AZURE_SQL_SERVER` and
  `AZURE_SQL_DATABASE` and never runs DDL in production. *Not yet verified against a live
  Azure SQL database.*

### Inspecting the local database (read-only)

```bash
sqlite3 -readonly -header -column registration-app/instance/registrations.db
```

```sql
-- Table definition
.schema registrations

-- How many registrations are stored
SELECT COUNT(*) AS total FROM registrations;

-- Latest registrations, without personal details
SELECT reference, campus, school, program, created_at
FROM registrations
ORDER BY created_at DESC
LIMIT 10;

-- Registrations per school and program
SELECT school, program, COUNT(*) AS total
FROM registrations
GROUP BY school, program
ORDER BY school, program;

-- Look up one registration by its reference
SELECT * FROM registrations WHERE reference = 'WIT-XXXXXXXX';
```

`-readonly` prevents accidental changes. Use synthetic data only.

A small read-only utility shows the same information without needing `sqlite3`, and never
prints names or email addresses:

```bash
python scripts/inspect_sqlite.py --recent 5
```

## Security

**In place**

- Strict Content Security Policy (own origin only, no inline scripts or styles),
  `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`
- CSRF protection with a random per-session token, compared in constant time
- Server-side validation with allow-lists; HTML output escaped by Jinja2; ORM queries only
- Session cookie `HttpOnly` and `SameSite=Lax`, plus `Secure` in production; no personal
  data in URLs; registration pages not cached (`Cache-Control: no-store`)
- Confirmation page limited to the submitting browser session and to 30 minutes (enforced
  on the server); no endpoint lists or retrieves registrations
- One-time submission token plus a UNIQUE database submission key against duplicate
  registrations, including simultaneous copies of one form
- Production refuses to start without a `SECRET_KEY` of at least 32 characters and a
  database setting, and never falls back to SQLite; on App Service it also refuses SQLite
  and any link setting that is not `https://`; no secret is stored in code; debug mode is
  forced off (even if `FLASK_DEBUG` is set)
- Azure SQL connection prepared without any password: managed identity, `Encrypt=yes`,
  `TrustServerCertificate=no`; settings are validated so they cannot weaken it
- Form contents are never logged; database failures log only the error type and SQLSTATE
- Dependencies scanned for known vulnerabilities with pip-audit (locally and in CI)
- Request size limit (16 KB) and generic error pages

**Outstanding before any real production use**

- Rate limiting (for example at the platform or gateway level)
- HTTPS-only, HSTS and SQL network restrictions applied on Azure (runbook prepared)
- Monitoring and alerting
- Data retention rules for stored registrations

The application is a demonstration and has not had an independent security assessment.
Details: [documentation/security.md](documentation/security.md).

## Testing

Run each app's unit tests from its own folder, because both apps have a module named `app`:

```bash
(cd information-app && pytest)
(cd registration-app && pytest)
pytest tests/tools tests/integration      # scripts, packaging and gunicorn integration tests
python scripts/validate_arm_templates.py  # offline checks of the instructor VM templates
ruff check .
ruff format --check .
python scripts/sync_design_tokens.py --check
pip-audit --strict -r information-app/requirements.txt
pip-audit --strict -r registration-app/requirements.txt
pip-audit --strict -r requirements-dev.txt
python scripts/package_app.py --output build --zip   # deployment archives with SHA-256
```

**Latest verified results (2026-12-04, local, final Phase 5 release preparation, after the
development database migration):** information app **27 passed**; registration app **180 passed**; repository
tests **54 passed** (21 gunicorn integration, 33 tooling), **261 in total**; Ruff lint and
format clean (56 files); design-system files in sync; pip-audit found no known
vulnerabilities in any of the three requirements files (including `pyodbc` 5.5.0). Tests use
temporary databases and never touch the development database (SHA-256 unchanged).

Deployment archives built and verified locally (reproducible; extracted into fresh virtual
environments with only their own `requirements.txt` and started with the Azure startup
command: `/health`, pages, static files and, for registration, `/health/ready` all 200):

| Archive | Files | Size | SHA-256 |
|---|---|---|---|
| `build/wit-information.zip` | 18 | 18,781 bytes | `10a0b80a4ca7e65c480d93ea019928017f95a19754c5180b908f2540cbfe6aa1` |
| `build/wit-registration.zip` | 21 | 35,217 bytes | `40517ce390aada26a49756594b59bf02f7a9c1811948d5e7cb43467c209c0541` |

These are locally verified packages, **not** Azure-verified deployments.

**Phase 7 local results (2026-12-06):** information 27, registration 180, tooling **69**
(including 36 new instructor-template tests) and gunicorn integration 21 passed, **297 in
total**; Ruff, format, design sync and pip-audit clean; `validate_arm_templates.py` OK for
both templates. Not yet run in GitHub Actions; the templates are not yet validated by Azure.

**GitHub Actions, Phase 5 (2026-12-04 UTC, pull request #4):** all five jobs passed on
GitHub-hosted Ubuntu runners with Python 3.13.18: information 27, registration 180, tooling
33 and gunicorn integration 21 passed; Ruff, format and design sync clean; pip-audit found no
known vulnerabilities in the three requirements files. The archives built by CI have the
same SHA-256 as the local ones above ([run 47280868859](../../actions/runs/47280868859)).

**Phase 4 results (2026-12-03):** information app 25 passed; registration app 133 passed;
repository tests 33 passed (17 gunicorn integration, 16 tooling).

**First GitHub Actions run (2026-12-04 UTC, pull request #3):** all five jobs passed on
GitHub-hosted Ubuntu runners with Python 3.13.18, with the Phase 4 test counts and
no known vulnerabilities reported by pip-audit ([run 47264547741](../../actions/runs/47264547741)).

### Continuous Integration

Every push and pull request to `main` or `develop` runs [`ci.yml`](.github/workflows/ci.yml)
on GitHub-hosted Ubuntu runners. The badge at the top of this README shows the latest
result for `develop`; because the repository is private, it is visible only to signed-in
users with access.

```mermaid
flowchart LR
    trigger([Push or pull request<br/>to main / develop]) --> quality[Lint, format,<br/>design sync]
    trigger --> unit[Unit tests<br/>information-app]
    trigger --> unit2[Unit tests<br/>registration-app]
    trigger --> audit[pip-audit<br/>vulnerability scan]
    quality --> integration[Packaging and<br/>gunicorn integration tests]
    unit --> integration
    unit2 --> integration
```

CI builds and tests only: it has no Azure credentials and deploys nothing. Details:
[documentation/ci-deployment-readiness.md](documentation/ci-deployment-readiness.md).

Manual and scripted browser checks were run in Chrome at 1440, 1280, 768, 390 and 320 px,
and without JavaScript. Test plan and results:
[documentation/testing-checklist.md](documentation/testing-checklist.md).

## Development roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 | Project initialization and GitHub setup | ✅ Complete |
| 2 | Design system and informational website | ✅ Complete |
| 3 | Registration website and local database persistence | ✅ Complete |
| 4 | CI and deployment readiness | ✅ Complete |
| 5 | Final local release preparation, Azure setup and information website deployment | 🟡 Local release preparation complete; Azure setup and deployment not started |
| 6 | Azure SQL and registration website deployment | ⏳ Planned |
| 7 | Instructor Windows Server and Ubuntu VM templates and deployments | 🟡 Templates prepared and validated locally; Template Specs and deployments not started |
| 8 | Cloud integration and functional verification | ⏳ Planned |
| 9 | Security, governance, backup and recovery | ⏳ Planned |
| 10 | Documentation, video and resource cleanup | ⏳ Planned |
| 11 | GitHub portfolio and LinkedIn showcase | ⏳ Planned |

The roadmap was revised after Phase 4 to reach a real Azure deployment sooner: the
informational website (no database) goes first, then Azure SQL with the registration
website. Provisioning is done in the Azure portal or CLI and deployment by manual ZIP
upload; GitHub Actions stays CI only.

### Remaining Azure-side verification (not yet done)

Local release preparation is complete; none of the following has been done or verified:

- **Subscription:** the demonstration is deployed to the author's personal Azure
  **Pay-As-You-Go** subscription (academic demonstration only). The proposed WIT production
  subscription architecture is unchanged and is not what this subscription represents. It has no credit or spending limit, so a Cost Management budget with alerts
  is created before any resource, and free tiers are preferred wherever eligible

- **Proposed SKUs, to verify before provisioning:** App Service Plan **F1 (Free, Linux)**
  if available and compatible with the subscription and both apps; **B1** only if F1 is
  insufficient, and only after separate approval (billed hourly while the plan exists).
  Azure SQL **serverless with the free offer**, if the subscription is eligible
- Information website: create the resources, ZIP deploy with remote build
  (`SCM_DO_BUILD_DURING_DEPLOYMENT=true`), then check HTTPS, pages, static files, security
  headers and `/health` on Azure
- Registration website: confirm that the App Service Python image provides unixODBC and
  **ODBC Driver 18 for SQL Server** (if not, alternatives are investigated then; none is
  introduced without approval)
- Azure SQL: apply `database/azure-sql-schema.sql`, create the managed-identity user with
  `SELECT, INSERT` only (`database/azure-sql-app-user.sql`), then verify the encrypted
  managed-identity sign-in, `/health/ready`, a synthetic registration, duplicate protection
  and SQLSTATE-only logging on Azure

The step-by-step runbook is [documentation/deployment-guide.md](documentation/deployment-guide.md).

## Screenshots

**Pending.** Screenshots will be added after they are reviewed and sanitized. Raw local
captures stay in `evidence/raw/` (git-ignored). See [evidence/README.md](evidence/README.md).

| View | Screenshot |
|---|---|
| Informational website (desktop and mobile) | Pending |
| Registration form and validation | Pending |
| Registration confirmation | Pending |
| Azure resources (after deployment) | Pending |

## Limitations and future improvements

**Current limitations**

- Local development stores registrations in SQLite. The Azure resources exist, but their functional verification (tests A-00 to A-05e) is not yet recorded in this repository
- Azure SQL connectivity is prepared but unverified: the ODBC driver's presence in the App
  Service image, the managed-identity sign-in, firewall rules and permissions can only be
  checked in Azure. pyodbc cannot load on the development Mac (no unixODBC, by decision);
  it is only needed in Azure
- Instructor VM templates: default size `Standard_D2als_v6` (the originally proposed `Standard_B2s` / `Standard_B1s` are not available to the demonstration subscription in Canada East; see [template-changes.md](documentation/template-changes.md)); the templates have not yet been validated by Azure
- No email delivery: the confirmation page says so explicitly
- No administrative interface and no user authentication
- No rate limiting (planned at the App Service level before public use)
- Duplicate protection is tested under concurrency on SQLite; the same behaviour on Azure
  SQL is still to be verified
- `/health/ready` proves basic database connectivity (`SELECT 1`), not that the schema is
  correct or that a registration can be saved
- Browser testing in Chrome only. Not yet tested: Safari, Firefox, real mobile devices,
  screen readers, actual 200 % browser zoom, and automated accessibility tools (axe,
  Lighthouse). Full WCAG conformance is **not** claimed

**Future improvements**

- Private endpoint for Azure SQL, Key Vault reference for `SECRET_KEY`, point-in-time
  restore testing (Phase 9)
- Application Insights monitoring for both web apps
- Bicep versions of the ARM templates

## Academic and portfolio context

This is an **educational demonstration**. WIT is a fictional institution, its programs are
illustrative, and the registration website is **not** an admissions system: a registration
is not an application, offer or enrollment.

The project comes from a four-person group assignment in a college cloud computing course.
This repository contains **only my individual workstream**. Identity, networking, storage,
the grading application, AKS and group-wide monitoring were delivered by other team
members and are not included or claimed here. The course brief, group report and team
information are not published.

The repository is private. No license has been chosen yet; all rights are reserved.

## Documentation

| Document | Contents |
|---|---|
| [architecture.md](documentation/architecture.md) | Components, code structure, workflow, data model, design decisions |
| [design-guidelines.md](documentation/design-guidelines.md) | Design tokens, components, accessibility, content rules |
| [security.md](documentation/security.md) | Implemented and planned security controls |
| [testing-checklist.md](documentation/testing-checklist.md) | Local, browser and Azure test cases with results |
| [ci-deployment-readiness.md](documentation/ci-deployment-readiness.md) | CI workflow, gunicorn, packaging, vulnerability scanning, configuration matrix, health checks, Azure SQL readiness checklist |
| [deployment-guide.md](documentation/deployment-guide.md) | Azure runbook: settings reference, Phase 5 information website, Phase 6 Azure SQL and registration website, ODBC driver checks, logs and troubleshooting, Phase 7 Template Specs in the portal |
| [resource-configuration.md](documentation/resource-configuration.md) | Planned Azure names, tags, Web App and Azure SQL settings, SKUs |
| [cost-management.md](documentation/cost-management.md) | What can incur charges, proposed SKUs, estimates |
| [template-changes.md](documentation/template-changes.md) | Instructor VM templates: Microsoft sources, every change and its purpose, image/size/quota checks, validation, open points |
| [implementation-log.md](documentation/implementation-log.md) | Work log and review findings |
