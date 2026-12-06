# Architecture

> **Status:** both websites run locally (Phases 2 and 3) and under gunicorn with CI verified
> on GitHub (Phase 4, complete), with SQLite for registrations. Azure SQL support and the
> deployment packages are prepared and tested locally (Phase 5 preparation). The instructor
> VM templates are prepared and validated locally (Phase 7). Azure components below are
> **planned** unless the implementation log records them as deployed.

## Data paths

```
Local development and automated tests (implemented)
  Flask ─► SQLAlchemy ─► SQLite file (registration-app/instance/, or a temporary file per test)

Azure (planned; ODBC driver presence and connectivity not yet verified)
  Browser ─HTTPS─► App Service front end (TLS ends here)
          ─HTTP─► gunicorn ─► Flask ─► SQLAlchemy (mssql+pyodbc) ─► pyodbc
          ─► Microsoft ODBC Driver 18 ─TLS, managed identity─► Azure SQL Database

Informational website: Browser ─HTTPS─► App Service ─► gunicorn ─► Flask (no database)
```

The same model and services code runs in both paths; only the configuration differs
(`DATABASE_URL` for SQLite, `AZURE_SQL_SERVER` + `AZURE_SQL_DATABASE` for Azure SQL).

## Context

The Western Institute of Technology (WIT) is a fictional polytechnic college with a
Calgary data centre and branch sites in Edmonton and Lethbridge. A four-person group
project designs a hybrid Azure environment for it. This repository covers one
workstream of that project: **websites, Azure SQL and the instructor VM templates.**

## Workstream components (target)

```
                    Internet (HTTPS only)
                           │
          ┌────────────────┴────────────────┐
          │  App Service Plan: asp-wit-web   │  (Linux B1, Canada East)
          │  ┌──────────────────────────┐    │
          │  │ app-wit-information-ll26 │────┼──► link (REGISTRATION_APP_URL)
          │  └──────────────────────────┘    │          │
          │  ┌──────────────────────────┐ ◄──┼──────────┘
          │  │ app-wit-registration-ll26│────┼──► system-assigned
          │  └──────────────────────────┘    │    managed identity
          └──────────────────────────────────┘          │
                                                        ▼
                                          ┌─────────────────────────────┐
                                          │ sql-wit-registration-ll26   │
                                          │  └─ sqldb-wit-registration  │
                                          │ Entra auth, restricted access│
                                          └─────────────────────────────┘

  rg-wit-instructor
  (Canada East)
    template-wit-win2019 ──► vm-wit-win2019   (Windows Server 2019 Datacenter)
    template-wit-ubuntu  ──► vm-wit-ubuntu    (Ubuntu Server 22.04 LTS, SSH keys only)
    each VM: NIC in the shared snet-instructor, private IP only (no public IP,
             no inbound RDP/SSH), Standard SSD, Trusted Launch,
             Standard_D2als_v6 by default, optional auto-shutdown

  rg-wit-network (Canada East)
  vnet-wit-main 10.100.0.0/16 (WIT V4 group report; shared, not created by the VM templates)
    GatewaySubnet 10.100.0.0/27 · snet-web 10.100.1.0/24 · snet-database 10.100.2.0/24
    snet-management 10.100.3.0/24 · snet-private-endpoints 10.100.4.0/24
    snet-instructor 10.100.5.0/24 + nsg-wit-instructor  ◄── instructor VM NICs
    Azure Policy: allowed images only
    sg-wit-it-instructors: scoped deployment rights
```

The two apps are linked only by a URL: the informational site links to the registration
app's address, read from the `REGISTRATION_APP_URL` setting. They share no code, files or
database, so each deploys and scales independently.

## Informational website structure (implemented)

```
information-app/
├── app.py            Application factory, routes (/ and /health), security headers,
│                     registration URL validation
├── content.py        Site content (navigation, campuses, schools) as frozen dataclasses
├── templates/
│   ├── base.html     Page shell: head, demo banner, header, main, footer
│   ├── index.html    Single page that includes each section in order
│   ├── macros/ui.html        Reusable macros: icon, logo, brand, button, section_header
│   ├── partials/header.html  Sticky header and primary navigation
│   ├── partials/footer.html  Footer navigation and disclaimer
│   └── sections/             hero, about, campuses, schools, register
├── static/
│   ├── css/tokens.css      Synced copy of design-system/tokens.css
│   ├── css/components.css  Synced copy of design-system/components.css
│   ├── css/style.css       Page-specific styles (mobile-first)
│   ├── js/main.js      Mobile menu toggle and active-section highlighting
│   └── images/favicon.svg
└── tests/            Pytest suite (27 tests)
```

**Separation of concerns:** content lives in `content.py`, routing and configuration in
`app.py`, and presentation in the templates and static files. Updating campus or school
text needs no template change.

**Concepts introduced in Phase 2**

| Concept | How it is used |
|---|---|
| Application factory with `test_config` | `create_app({...})` lets tests override settings (for example the registration URL) without environment variables |
| Context processor | Injects shared values (navigation, institution name, registration URL) into every template |
| Jinja `include` and macros | `include` places a partial template; a macro is a reusable template function (for example `button()`), keeping markup consistent |
| Security headers via `after_request` | Every response gets a Content Security Policy (CSP), `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` |
| Progressive enhancement | The page works without JavaScript; JavaScript only adds the collapsible menu and section highlighting |
| `IntersectionObserver` | A browser API that reports when a section crosses the middle of the viewport, used to set `aria-current` on the matching navigation link |
| CSS subgrid | School cards share their parent grid's row tracks, so titles, descriptions and dividers line up across cards |

## Registration website structure (implemented, Phase 3)

```
registration-app/
├── app.py        Application factory, routes, error handlers, context processor
├── config.py     Development / testing / production settings from environment variables
├── content.py    Allow-listed campuses, schools and programs (frozen dataclasses)
├── forms.py      Server-side validation and normalization of the form
├── security.py   CSRF and one-time submission tokens, security headers, URL validation
├── database.py   Engine and sessions; Azure SQL URL (managed identity); readiness check
├── models.py     SQLAlchemy model: Registration
├── services.py   Reference generation, save with retry, lookup
├── conftest.py   Forces APP_ENV=testing before tests import the app
├── templates/    base, index (form), success (confirmation), error, macros, partials
├── static/       tokens.css + components.css (synced), style.css, main.js, favicon
└── tests/        Pytest suite (180 tests)
```

### Registration workflow

```
GET /            Form (CSRF token and one-time submission token in the signed session cookie)
POST /register   CSRF check → submission-token check → validate → save in one transaction
                 ├─ already saved → 303 to the original confirmation, nothing saved
                 ├─ stale token   → 409, values shown with a new token, nothing saved
                 ├─ invalid       → 400, errors and values shown (token stays valid)
                 ├─ save failed   → 503, generic message, nothing stored (token stays valid)
                 ├─ same submission key already stored (a simultaneous copy of this form)
                 │                → 303 to the original confirmation, nothing saved
                 └─ saved         → token used up; reference + save time in the session → 303
GET /confirmation  Shows that one record for 30 minutes after saving, then redirects to /
GET /health        Liveness (no database)
GET /health/ready  SELECT 1: 200 ready / 503 unavailable
```

`GET /register` redirects to the form. `/confirmation` without a reference in the
session redirects to the form. There is no route that looks up a registration by an id
or reference supplied in the URL.

### Data model

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `reference` | string(20) | `WIT-` + 8 characters, **unique** |
| `submission_key` | string(64), ASCII | SHA-256 of the form's one-time token, **unique**: one row per form |
| `first_name`, `last_name` | string(100) | Normalized (NFC, single spaces) |
| `email` | string(254) | Domain lowercased |
| `campus`, `school` | string(50) | Allow-listed codes |
| `program` | string(100) | Allow-listed code, must belong to the school |
| `created_at` | datetime | UTC, set by the app |

The same model is used for SQLite now and Azure SQL later (`database/azure-sql-schema.sql`).
Text columns use SQLAlchemy `Unicode`, which compiles to `NVARCHAR` on SQL Server. Locally
the app creates the table on first start (and stops with migration instructions if an
existing local table is older than the model); in production it never runs DDL and the
schema is applied by script.

**Portability notes for Phases 5 and 6** (not yet verified on a live Azure SQL database):

- SQLite returns `created_at` without a time zone (values are UTC); Azure SQL stores
  `DATETIMEOFFSET`. Code that compares timestamps should treat naive values as UTC.
- SQLite does not enforce `VARCHAR` lengths; Azure SQL does. Server-side validation already
  limits every field to its column length.
- The app builds the Azure SQL connection itself (`database.azure_sql_url`), so no
  hand-encoded `odbc_connect` URL is needed. Managed-identity sign-in
  (`Authentication=ActiveDirectoryMsi`) and the ODBC driver's presence must be verified on
  App Service.
- A UNIQUE violation is an `IntegrityError` on both databases. After one, the app looks up
  the submission key to tell a duplicate form from a reference collision; any other error
  is never treated as success.
- String comparison in Azure SQL follows the database collation (case-insensitive by
  default), unlike SQLite; references are upper-case, so lookups are unaffected.

### Concepts introduced in Phase 3

| Concept | How it is used |
|---|---|
| Frontend vs backend validation | `main.js` gives instant feedback with the same messages, but only `forms.py` decides. A request sent without the browser (for example with `curl`) is still fully validated |
| Allow-list validation | Campus, school and program must be one of the known codes, and the program must belong to the chosen school |
| CSRF (cross-site request forgery) | Another site could make a visitor's browser post the form. Each session gets a random token, embedded as a hidden field and compared in constant time on every POST; a missing or wrong token gives 400 |
| Transaction, commit and rollback | A transaction groups database changes so they all happen or none do. `session_factory.begin()` commits when the block ends and rolls back on any error, so a failed save leaves no partial row |
| Unique constraint | The database rejects a second row with the same `reference`. The app catches that error and retries with a new reference (up to 5 attempts) |
| Post/Redirect/Get (PRG) | After a successful POST the server answers with a 303 redirect to `/confirmation`. Refreshing the confirmation page repeats a harmless GET instead of re-submitting the form |
| Session-bound confirmation | The reference is kept in the signed session cookie, not the URL, so personal data never appears in links, history or logs |
| Test database isolation | Each test gets its own temporary SQLite file (`tmp_path`); the module-level app uses in-memory SQLite. Tests never touch `instance/registrations.db` |
| Progressive enhancement | Without JavaScript the program list shows all programs grouped by school, and the browser's native validation still applies |

## Build, test and deployment flow (Phases 4 and 5)

```
 developer ──push / PR──► GitHub Actions CI (ubuntu-latest, Python 3.13, read-only token)
                            ├─ quality:      ruff check · ruff format --check · design sync
                            ├─ unit-tests:   information-app │ registration-app (separately)
                            ├─ dependency-audit: pip-audit --strict (3 requirement files)
                            └─ integration:  package_app.py → gunicorn from each package
                                             → HTTP workflow + production-config checks
                          (no deployment step; no Azure credentials)

 Phases 5–6 (planned, manual): package_app.py --zip → build/wit-information.zip,
                    build/wit-registration.zip → az webapp deploy (ZIP) → Oryx installs
                    requirements.txt → App Service runs `gunicorn ... app:app` with the
                    application settings as environment variables
```

Each Web App's deployment root is the contents of its own app folder (`app.py` and
`requirements.txt` at the top). Details, the configuration matrix and the health-check
design are in [ci-deployment-readiness.md](ci-deployment-readiness.md).

## Design decisions

| Decision | Rationale |
|---|---|
| Two independent Flask apps on one App Service Plan | Matches the group design (Figure 6); one plan keeps cost low while each app deploys separately |
| Single-page informational site with section anchors | Meets the navigation requirement without extra routes or templates to maintain |
| Registration URL from configuration, validated | Works locally and on Azure with no code change; rejects `javascript:` and relative URLs |
| Strict CSP (`'self'` only, no inline scripts or styles) | Limits the impact of any injected markup; possible because all assets are local |
| Tokens and shared components copied per app, with a sync script | Shared design without a runtime dependency between deployment folders |
| SQLite locally, Azure SQL in the cloud | Fast local development at no cost; same SQLAlchemy models in both |
| CSRF built on Flask's signed session, no extra library | Small, testable implementation; avoids a new dependency |
| Reference in the session, PRG redirect | No personal data in URLs; refresh-safe confirmation |
| No email, admin dashboard or authentication | Out of scope for this phase; the UI never claims an email was sent |
| Debug mode forced off in both app factories | `FLASK_DEBUG=1` would otherwise enable debug mode under gunicorn; `flask run` still honours it locally |
| Integration tests with real gunicorn processes and the standard library | Tests the production server path without adding a browser framework |
| `/health` stays dependency-free (liveness); `/health/ready` checks the database | A database outage should not make App Service replace healthy instances; readiness is checked by hand |
| Duplicate protection in the session **and** the database | The session token handles Back/refresh; the UNIQUE `submission_key` also stops simultaneous copies, on SQLite and Azure SQL alike |
| Azure SQL connection built from two settings | No hand-written connection string to get wrong; encryption, certificate validation and managed identity cannot be switched off by configuration |
| Built-in Python runtime, ZIP deploy, no container | Simplest hosting; depends on the image providing ODBC Driver 18 (to verify; alternatives need approval) |
| Managed identity for SQL, least-privilege user | No database password anywhere; the app identity can only SELECT and INSERT on `dbo.registrations` |
| Microsoft-derived ARM templates and Template Specs | Repeatable, versioned instructor self-service deployments |
| Azure Policy for allowed images | Enforces the two approved operating systems for instructors |

## Out of scope for this repository

Identity tenant design, networking/VPN, file shares, video notifications, the grading
application, AKS, backup vaults and group-wide monitoring are owned by other
workstreams of the group project.
