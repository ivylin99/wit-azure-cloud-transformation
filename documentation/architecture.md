# Architecture

## Components

| Component | Responsibility | Runtime dependencies |
|---|---|---|
| Information app (`information-app/`) | Single-page college website; links to the registration app | Flask, gunicorn |
| Registration app (`registration-app/`) | Registration form, validation, persistence, confirmation | Flask, SQLAlchemy, gunicorn, pyodbc (Azure SQL only) |
| Database | `registrations` table | SQLite locally; Azure SQL Database on Azure |
| VM templates (`infrastructure/templates/`) | Windows Server 2019 and Ubuntu 22.04 LTS instructor VMs in an existing subnet | Azure Resource Manager |

The two web apps share no code or files at runtime. Each has its own `requirements.txt`,
its own copy of the design-system CSS and its own deployment package. They are linked only
by URL settings (`REGISTRATION_APP_URL`, `INFORMATION_APP_URL`), so each can be deployed,
restarted or scaled on its own.

## Data paths

```
Local development and tests
  Browser ─HTTP─► Flask dev server or gunicorn ─► Flask ─► SQLAlchemy ─► SQLite file

Azure
  Browser ─HTTPS─► App Service front end (TLS ends here)
          ─HTTP─► gunicorn ─► Flask ─► SQLAlchemy (mssql+pyodbc) ─► pyodbc
          ─► ODBC Driver 18 ─encrypted, managed-identity token─► Azure SQL Database

  The information app follows the same path without a database.
```

The same model and service code runs in both paths. Only the configuration differs:
`DATABASE_URL` (or the default SQLite file) locally, `AZURE_SQL_SERVER` and
`AZURE_SQL_DATABASE` on Azure.

## Information app

```
information-app/
├── app.py         Application factory, routes (/ and /health), security headers,
│                  registration URL validation
├── content.py     Navigation, campuses and schools as frozen dataclasses
├── templates/     base.html, index.html, macros/ui.html, partials/, sections/
├── static/        css/ (tokens.css and components.css synced from design-system/,
│                  style.css), js/main.js, images/favicon.svg
└── tests/
```

Content lives in `content.py`, routing and configuration in `app.py`, and presentation
in the templates. The page works without JavaScript; `main.js` adds the collapsible menu
and highlights the section in view.

## Registration app

```
registration-app/
├── app.py         Application factory, routes, error handlers
├── config.py      Development, testing and production settings from environment variables
├── content.py     Allow-listed campuses, schools and programs
├── forms.py       Server-side validation and normalization
├── security.py    CSRF and one-time submission tokens, security headers, URL validation
├── database.py    Engine and sessions, Azure SQL connection, readiness check
├── models.py      SQLAlchemy model: Registration
├── services.py    Reference generation, save with retry, lookup
├── templates/     base, index (form), success (confirmation), error
├── static/
└── tests/
```

### Request flow

```
GET  /              Form, with a CSRF token and a one-time submission token in the
                    signed session cookie
POST /register      CSRF check → submission-token check → validation → save in one transaction
                    ├─ invalid input            → 400, form shown again with errors
                    ├─ form already saved       → 303 to the original confirmation
                    ├─ stale or missing token   → 409, values kept, new token issued
                    ├─ database error           → 503 "not saved"; nothing stored
                    └─ saved                    → 303 to /confirmation
GET  /confirmation  The saved registration, for the submitting session only, for 30 minutes
GET  /health        Liveness (no database access)
GET  /health/ready  SELECT 1 on the database: 200 ready or 503 unavailable
```

There is no route that lists registrations or looks one up from a value in the URL.

### Duplicate protection

1. **Session token.** Each form carries a one-time token that is used up only after the
   database commit. Sending the same form again (Back and submit, a second click) leads to
   the original confirmation.
2. **Database constraint.** Each row stores `submission_key`, the SHA-256 of the token,
   under a UNIQUE constraint. Copies of one form that arrive at the same moment all pass
   the session check, but only the first insert succeeds; the others are rolled back and
   redirected to the same confirmation.

References (`WIT-` plus 8 random characters) are also UNIQUE. A reference collision
rolls back and retries with a new reference, up to five times.

### Data model

| Column | Type | Notes |
|---|---|---|
| `id` | integer | Primary key |
| `reference` | string(20) | Unique |
| `submission_key` | string(64), ASCII | Unique; SHA-256 of the form token |
| `first_name`, `last_name` | string(100) | Unicode-normalized |
| `email` | string(254) | Domain lowercased |
| `campus`, `school` | string(50) | Allow-listed codes |
| `program` | string(100) | Allow-listed code that must belong to the school |
| `created_at` | datetime | UTC; `DATETIMEOFFSET` on SQL Server |

Text columns use SQLAlchemy `Unicode` (`NVARCHAR` on SQL Server). Locally the app creates
the table on first start; in production it never runs DDL and the schema comes from
`database/azure-sql-schema.sql`.

### Azure SQL connection

On Azure the registration app reads only `AZURE_SQL_SERVER` and `AZURE_SQL_DATABASE` and
builds the connection itself (`registration-app/database.py`):

```text
Driver={ODBC Driver 18 for SQL Server};Server=tcp:<server>.database.windows.net,1433;
Database=<database>;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;
Authentication=ActiveDirectoryMsi
```

- `ActiveDirectoryMsi` without a user ID makes the ODBC driver sign in with the web app's
  **system-assigned managed identity**; no user name, password or token is stored.
- The SQL server uses Microsoft Entra-only authentication. The identity's contained
  database user (`database/azure-sql-app-user.sql`) has `SELECT` and `INSERT` on
  `dbo.registrations` only.
- The server name must be a `*.database.windows.net` host and the database name may only
  contain letters, digits, `-` and `_`, so settings cannot add or weaken options.
- 30 s sign-in and query timeouts; pooled connections are checked before use and replaced
  after 30 minutes.

## Build, test and deployment flow

```
developer ─push / pull request─► GitHub Actions (ubuntu-latest, Python 3.13, read-only token)
                                   ├─ lint, format, design-system sync
                                   ├─ unit tests (each app separately)
                                   ├─ pip-audit (three requirements files)
                                   └─ build packages → gunicorn integration tests
                                 (no deployment step and no Azure credentials)

manual:  scripts/package_app.py --zip → build/wit-information.zip, build/wit-registration.zip
         → az webapp deploy (ZIP) → Oryx installs requirements.txt
         → App Service starts gunicorn with application settings as environment variables
```

## VM templates

Each template deploys one VM and its NIC into an existing subnet, identified by the
`subnetId` parameter. The network, its NSG, RBAC assignments and any Azure Policy are
managed separately, so VM deployments cannot change them. See
[infrastructure/templates/README.md](../infrastructure/templates/README.md).

## Design decisions

| Decision | Reason |
|---|---|
| Two independent Flask apps on one App Service Plan | Separate deployments at the cost of one plan |
| URLs between the apps come from validated settings | Works locally and on Azure without code changes; rejects `javascript:` and relative URLs |
| SQLite locally, Azure SQL in the cloud, one ORM model | Free, fast local development with the same code path |
| Azure SQL connection built from two settings | Encryption, certificate validation and managed identity cannot be turned off by configuration |
| Managed identity with `SELECT` and `INSERT` only | No database password exists; the app cannot change or delete data |
| `/health` without database access; `/health/ready` with it | A database outage should not make App Service replace healthy web servers |
| Duplicate protection in the session and in the database | Handles resubmission and truly simultaneous copies |
| Strict CSP with only local assets | Limits the impact of injected markup; no third-party scripts, fonts or trackers |
| Design-system CSS copied into each app by a sync script | Shared look without a runtime dependency between deployment packages |
| Built-in Python runtime and ZIP deploy, no container | Simplest hosting; relies on the image providing ODBC Driver 18 |
| VM templates reference, never declare, the network | Many VMs can share one subnet and NSG; deleting a VM leaves the network intact |
