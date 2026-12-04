# WIT Cloud Transformation: Web Applications, Database and VM Templates

[![CI](../../actions/workflows/ci.yml/badge.svg?branch=develop)](../../actions/workflows/ci.yml?query=branch%3Adevelop)

An academic cloud infrastructure project for the **Western Institute of Technology (WIT)**,
a fictional polytechnic college. This repository holds two independently deployable Flask
web applications, the registration database design and, in later phases, Azure
infrastructure automation for instructor virtual machines.

> **Status: Phase 4 of 11 (CI and deployment readiness) complete.** Both websites run
> locally, store registrations in SQLite and are tested under the production server
> (gunicorn). GitHub Actions CI runs on every push and pull request to `main` and `develop`.
> **No Azure resources have been created.** Everything described as *planned* below has not
> been built or deployed.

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
| Deployment packages per app (build and verification script) | ✅ Implemented and verified locally |
| Dependency vulnerability scanning (pip-audit) | ✅ Implemented and run locally |
| GitHub Actions CI workflow | ✅ Implemented and passing on GitHub-hosted runners |
| Production configuration (secure cookies, required secrets, no table creation, debug off) | 🟡 Implemented, awaiting cloud verification |
| Azure SQL schema script and SQL Server–compatible model | 🟡 Implemented, awaiting cloud verification (checked at DDL level only) |
| Azure SQL connectivity (ODBC, managed identity) | ⏳ Planned (Phases 5 and 8) |
| Instructor VM ARM templates | ⏳ Planned (Phase 6) |
| Azure infrastructure and app deployment | ⏳ Planned (Phases 7 and 8) |
| RBAC, Azure Policy and backup | ⏳ Planned (Phase 9) |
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
- **Duplicate protection:** a one-time submission token, used up only after the database
  commit, so a form sent again (Back and submit, a second click) leads to the original
  confirmation instead of a second record; corrections after validation errors and retries
  after database failures still work
- Generic error pages, a live review of entered values, and protection against double
  clicks on the submit button

Both sites share one navy, white and teal design system, link to each other through
configurable URLs, and use responsive, mobile-first layouts.

## Architecture

### Current local architecture

```mermaid
flowchart LR
    browser([Web browser])
    subgraph local [Local development machine]
        info["Informational website<br/>Flask · port 5050"]
        reg["Registration website<br/>Flask · port 5001"]
        db[("SQLite<br/>registration-app/instance/<br/>registrations.db")]
    end
    browser -->|HTTP| info
    browser -->|HTTP| reg
    info -. "link: REGISTRATION_APP_URL" .-> reg
    reg -. "link: INFORMATION_APP_URL" .-> info
    reg -->|SQLAlchemy ORM| db
```

The apps share no code or files at runtime. Each has its own copy of the design-system
CSS, its own `requirements.txt` and its own tests.

### Planned Azure architecture *(not deployed)*

```mermaid
flowchart LR
    users([Students and visitors])
    subgraph rg [Resource group rg-wit-academic · Canada Central · PLANNED]
        subgraph plan [App Service Plan asp-wit-web · Linux]
            infoapp["Web app: Informational website<br/>gunicorn app:app"]
            regapp["Web app: Registration website<br/>gunicorn app:app<br/>system-assigned managed identity"]
        end
        subgraph sql [Azure SQL logical server]
            sqldb[("Azure SQL Database<br/>registrations")]
        end
    end
    users -->|HTTPS| infoapp
    users -->|HTTPS| regapp
    infoapp -. link .-> regapp
    regapp -->|"ODBC Driver 18 · Microsoft Entra<br/>managed identity, no password"| sqldb
```

Only the registration app connects to the database. The informational app is static
content and has no database access. Each Web App receives only its own deployment package
(built by `scripts/package_app.py`), configured through App Service application settings.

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
        R->>D: BEGIN, INSERT registration with a random reference
        alt Saved
            D-->>R: COMMIT
            R-->>B: 303 redirect to /confirmation (reference kept in the session)
            B->>R: GET /confirmation
            R->>D: SELECT the registration for this session's reference
            R-->>B: Confirmation page with the reference (for 30 minutes)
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
| Backend | Python 3.13, Flask 3.1, gunicorn (verified locally) | gunicorn on App Service |
| Database | SQLite, SQLAlchemy 2 ORM | Azure SQL Database, `pyodbc` with Microsoft ODBC Driver 18 |
| Cloud infrastructure | — | Azure App Service (Linux), Azure SQL, Azure Virtual Machines |
| Infrastructure as Code | — | ARM templates, Template Specs (Bicep as a possible later step) |
| Security | CSP and security headers, CSRF tokens, server-side validation, signed session cookies | Managed identity, Microsoft Entra authentication, RBAC, Azure Policy, HTTPS only |
| Testing | Pytest, Ruff (lint and format), design-system sync check, gunicorn integration tests | — |
| CI and supply chain | GitHub Actions workflow, pip-audit | Continuous delivery to App Service (manual approval) |
| Development tools | Git, GitHub, Python virtual environment, Chrome DevTools | Azure CLI |

No frontend framework, CSS framework or Node.js build step is used.

## Repository structure

```
WIT-Cloud-Project/
├── information-app/      Informational website (independent Flask app)
│   ├── templates/        Page shell, partials, sections, Jinja macros
│   ├── static/           CSS (synced design system + page styles), JavaScript, favicon
│   └── tests/
├── registration-app/     Student registration website (independent Flask app)
│   ├── app.py            Routes and application factory
│   ├── forms.py          Server-side validation
│   ├── models.py         SQLAlchemy model
│   ├── services.py       Saving registrations and generating references
│   ├── security.py       CSRF, security headers, URL validation
│   ├── templates/  static/  tests/
│   └── instance/         Local SQLite database (created on first run, git-ignored)
├── design-system/        Source of truth for shared CSS (tokens.css, components.css)
├── database/             SQLite and Azure SQL schema scripts
├── tests/                Repository-level tests: gunicorn integration and tooling scripts
├── .github/workflows/    GitHub Actions CI (ci.yml)
├── arm-templates/        Instructor VM templates (planned)
├── scripts/              Design sync, deployment packaging, read-only SQLite inspection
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
| `DATABASE_URL` | Registration | SQLite in `registration-app/instance/`; **required** in production |

To use your own values, copy the template and load it into the current shell:

```bash
cp .env.example .env          # .env is git-ignored; never commit it
set -a; source .env; set +a
```

### 4. Database initialization

No manual step is needed. On first start, the registration app creates
`registration-app/instance/registrations.db` and its `registrations` table.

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
- **Model:** one `registrations` table: `id`, unique `reference`, `first_name`,
  `last_name`, `email`, `campus`, `school`, `program` (codes, not labels) and `created_at`
  (UTC). Text columns are Unicode, which maps to `NVARCHAR` on SQL Server.
- **Planned Azure SQL:** the schema in `database/azure-sql-schema.sql` will be applied by
  script; the app will connect with `pyodbc` and ODBC Driver 18 using its managed
  identity, with data read/write permissions only. Only `DATABASE_URL` changes; the
  application code does not. *Azure SQL compatibility has not yet been verified against a
  live database.*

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
- One-time submission token against accidental duplicate registrations
- Production refuses to start without a `SECRET_KEY` of at least 32 characters and a
  `DATABASE_URL`; no secret is stored in code; debug mode is forced off (even if
  `FLASK_DEBUG` is set)
- Form contents are never logged; failures log only the error type
- Dependencies scanned for known vulnerabilities with pip-audit (locally and in CI)
- Request size limit (16 KB) and generic error pages

**Outstanding before any real production use**

- Rate limiting (for example at the platform or gateway level)
- HTTPS-only and HSTS on App Service, managed identity and network restrictions for SQL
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
ruff check .
ruff format --check .
python scripts/sync_design_tokens.py --check
pip-audit --strict -r information-app/requirements.txt -r registration-app/requirements.txt
```

**Latest verified results (2026-12-03, local):** information app **25 passed**; registration
app **133 passed**; repository tests **33 passed** (17 gunicorn integration, 16 tooling);
Ruff lint and format clean; design-system files in sync; pip-audit found no known
vulnerabilities. Tests use temporary databases and never touch the development database.

**First GitHub Actions run (2026-12-04 UTC, pull request #3):** all five jobs passed on
GitHub-hosted Ubuntu runners with Python 3.13.18, with the same test counts as above and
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
| 4 | Database verification, integration testing and CI | ✅ Complete |
| 5 | Azure SQL and ODBC preparation | ⏳ Planned |
| 6 | Windows Server and Ubuntu ARM templates | ⏳ Planned |
| 7 | Azure infrastructure deployment | ⏳ Planned |
| 8 | Application deployment and database integration | ⏳ Planned |
| 9 | RBAC, policies, security and backup | ⏳ Planned |
| 10 | Documentation, video and resource cleanup | ⏳ Planned |
| 11 | Portfolio and LinkedIn showcase | ⏳ Planned |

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

- Registrations are stored in local SQLite only; Azure deployment is pending
- No email delivery: the confirmation page says so explicitly
- No administrative interface and no user authentication
- No rate limiting (planned at the App Service level before public use)
- Duplicate protection covers forms sent again one after another, not identical requests
  sent at the same moment (for example, very fast double clicks with JavaScript off);
  full protection needs a unique key in the database (planned for Phase 5)
- Browser testing in Chrome only. Not yet tested: Safari, Firefox, real mobile devices,
  screen readers, actual 200 % browser zoom, and automated accessibility tools (axe,
  Lighthouse). Full WCAG conformance is **not** claimed
- `/health` confirms the process is running, not that a database is reachable

**Future improvements**

- A database readiness endpoint (`/health/ready`) with Azure SQL (Phase 5)
- Azure SQL with managed identity, private endpoint and point-in-time restore testing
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
| [ci-deployment-readiness.md](documentation/ci-deployment-readiness.md) | CI workflow, gunicorn, packaging, vulnerability scanning, configuration matrix, health checks, Phase 5 checklist |
| [deployment-guide.md](documentation/deployment-guide.md) | Local setup and the planned Azure deployment |
| [resource-configuration.md](documentation/resource-configuration.md) | Planned Azure names, tags and SKUs |
| [cost-management.md](documentation/cost-management.md) | Cost principles and estimates |
| [template-changes.md](documentation/template-changes.md) | ARM template change record |
| [implementation-log.md](documentation/implementation-log.md) | Work log and review findings |
