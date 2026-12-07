# WIT — Azure-Ready College Web Applications and VM Templates

[![CI](../../actions/workflows/ci.yml/badge.svg?branch=main)](../../actions/workflows/ci.yml?query=branch%3Amain)

Two Flask web applications for a fictional college, a registration database that runs on
SQLite locally and Azure SQL Database in the cloud, and two reusable ARM templates for
instructor virtual machines.

## Contents

1. [Project Overview](#1-project-overview)
2. [Features](#2-features)
3. [Architecture](#3-architecture)
4. [Technology Stack](#4-technology-stack)
5. [Repository Structure](#5-repository-structure)
6. [Local Setup](#6-local-setup)
7. [Running the Applications](#7-running-the-applications)
8. [Database Configuration](#8-database-configuration)
9. [Azure Deployment](#9-azure-deployment)
10. [Reusable VM Templates](#10-reusable-vm-templates)
11. [Security Considerations](#11-security-considerations)
12. [Testing](#12-testing)
13. [Project Status and Academic Context](#13-project-status-and-academic-context)
14. [Credits and References](#14-credits-and-references)

## 1. Project Overview

The Western Institute of Technology (WIT) is a fictional polytechnic college with a main
campus in Calgary and branch campuses in Edmonton and Lethbridge. This repository contains
three deliverables:

| Deliverable | Folder | Summary |
|---|---|---|
| Information website | [`information-app/`](information-app/) | Flask site describing the college, its campuses, schools and program areas, with links to the registration site |
| Student registration website | [`registration-app/`](registration-app/) | Flask application that validates and stores student registrations (SQLite locally, Azure SQL Database on Azure) |
| Instructor VM templates | [`infrastructure/templates/`](infrastructure/templates/) | Customized Microsoft Quickstart ARM templates for Windows Server 2019 and Ubuntu Server 22.04 LTS |

Each web application is self-contained: it has its own `requirements.txt`, tests and
deployment package, and the two apps are linked only by configurable URLs.

## 2. Features

### Information website

- Responsive single-page site: introduction, About, Campuses, Schools and a registration
  call-to-action
- Section navigation with a collapsible mobile menu; works without JavaScript
- Campus and school content kept in one Python module (`content.py`), separate from the
  templates
- Registration links read from the `REGISTRATION_APP_URL` setting and validated at startup
- `/health` endpoint for App Service health checks

### Student registration website

- Form for personal details, campus, school and program, with a review step
- Program list filtered by the selected school; without JavaScript all programs are shown,
  grouped by school
- Validation in the browser for convenience and on the server as the authority:
  required fields, name and email format, allow-listed campus, school and program codes,
  and a program that must belong to the selected school
- Each registration is saved in one database transaction and receives a unique reference
  such as `WIT-7KQ3M9XA`
- Confirmation page after a redirect (Post/Redirect/Get), visible only to the submitting
  browser session for 30 minutes
- Duplicate protection: a one-time form token, plus a UNIQUE submission key in the
  database, so a resubmitted or double-clicked form creates exactly one record
- SQLite for local development; Azure SQL Database with a **system-assigned managed
  identity** (no database password) on Azure
- `/health` (liveness) and `/health/ready` (database connectivity) endpoints

Both sites share one design system (navy, white and teal), defined once in
[`design-system/`](design-system/) and copied into each app by a sync script.

### Reusable VM templates

- Windows Server 2019 Datacenter (Gen2) and Ubuntu Server 22.04 LTS (Gen2)
- The VM joins an **existing** virtual network subnet, passed as a resource ID; the
  templates create no virtual network, subnet, NSG or public IP address
- Private IP only; Windows uses a password entered at deployment time, Ubuntu uses SSH
  public-key authentication with password sign-in disabled
- Trusted Launch, Standard SSD OS disk, consistent names and tags, optional daily
  auto-shutdown
- Microsoft's original templates are kept unmodified next to the customized versions

## 3. Architecture

```mermaid
flowchart LR
    users([Students and visitors])

    subgraph local [Local development]
        linfo["Information app<br/>Flask · port 5050"]
        lreg["Registration app<br/>Flask · port 5001"]
        lite[("SQLite<br/>registration-app/instance/")]
        lreg --> lite
        linfo -. link .-> lreg
    end

    subgraph azure [Azure deployment · resources provisioned separately]
        subgraph plan [Linux App Service Plan · Python 3.13 · gunicorn]
            ainfo["Information web app"]
            areg["Registration web app<br/>system-assigned managed identity"]
        end
        sqldb[("Azure SQL Database<br/>dbo.registrations")]
        ainfo -. "REGISTRATION_APP_URL" .-> areg
        areg -->|"Encrypted connection<br/>Microsoft Entra token, no password"| sqldb
    end

    subgraph iac [Reusable ARM templates]
        win["Windows Server 2019 VM"]
        ubu["Ubuntu 22.04 LTS VM"]
        subnet["Existing VNet subnet<br/>(created separately)"]
        win --> subnet
        ubu --> subnet
    end

    users -->|HTTPS| ainfo
    users -->|HTTPS| areg
```

- **Local:** Flask's development server, SQLite, no Azure dependency.
- **Azure:** both apps run on one Linux App Service Plan, each deployed from its own ZIP
  package. The registration app connects to Azure SQL Database with ODBC Driver 18 and its
  managed identity. The App Service Plan, web apps and SQL resources are created by hand
  (portal or Azure CLI) following the [deployment guide](documentation/azure-deployment.md);
  this repository does not provision them automatically.
- **Templates:** deploy individual VMs into an existing subnet. The network, its NSG and
  any RBAC or Azure Policy settings are configured separately.

More detail: [documentation/architecture.md](documentation/architecture.md).

## 4. Technology Stack

| Area | Technology |
|---|---|
| Backend | Python 3.13, Flask 3.1, gunicorn |
| Frontend | Jinja2 templates, HTML5, CSS (custom properties, grid), vanilla JavaScript; no frameworks or build step |
| Database | SQLAlchemy 2 ORM; SQLite (local); Azure SQL Database via `pyodbc` and Microsoft ODBC Driver 18 |
| Cloud | Azure App Service (Linux, built-in Python runtime), Azure SQL Database, Azure Virtual Machines |
| Infrastructure as code | ARM templates (JSON), Azure Template Specs |
| Quality | Pytest, Ruff (lint and format), pip-audit, GitHub Actions |

## 5. Repository Structure

```
.
├── information-app/            Information website (Flask)
│   ├── app.py                  Application factory, routes, security headers
│   ├── content.py              Campus, school and navigation content
│   ├── templates/  static/     Jinja templates; CSS, JavaScript, favicon
│   └── tests/
├── registration-app/           Student registration website (Flask)
│   ├── app.py                  Application factory, routes, health endpoints
│   ├── config.py               Development, testing and production settings
│   ├── database.py             Engine, Azure SQL connection (managed identity), readiness check
│   ├── forms.py  models.py     Server-side validation; SQLAlchemy model
│   ├── services.py             Saving registrations, reference generation
│   ├── security.py             CSRF and submission tokens, headers, URL checks
│   ├── templates/  static/
│   └── tests/
├── database/                   SQLite schema, Azure SQL schema, Azure SQL app-user permissions
├── infrastructure/templates/   ARM templates, Microsoft originals, third-party notices
│   ├── windows-server-2019/
│   └── ubuntu-2204/
├── design-system/              Shared CSS tokens and components (source of truth)
├── scripts/                    Packaging, design sync, template validation, SQLite utilities
├── tests/                      Gunicorn integration tests and script tests
├── documentation/              Architecture, Azure deployment, security, testing, design
├── .github/workflows/ci.yml    Continuous integration
├── .env.example                Settings reference (no secrets)
├── pyproject.toml              Ruff and Pytest settings
└── requirements-dev.txt        Development tools
```

## 6. Local Setup

Requirements: Python 3.13 and Git. Commands are for macOS or Linux shells.

```bash
git clone <repository-url> wit-azure-cloud-transformation
cd wit-azure-cloud-transformation
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r information-app/requirements.txt \
            -r registration-app/requirements.txt \
            -r requirements-dev.txt
```

No configuration is needed for local use. The apps read settings from environment
variables and do not load `.env` files themselves. To override defaults:

```bash
cp .env.example .env            # .env is git-ignored
set -a; source .env; set +a
```

| Variable | App | Local default |
|---|---|---|
| `REGISTRATION_APP_URL` | Information | `http://127.0.0.1:5001` |
| `INFORMATION_APP_URL` | Registration | `http://127.0.0.1:5050` |
| `APP_ENV` | Registration | `development` (also `testing`, `production`) |
| `SECRET_KEY` | Registration | Random key per start; required (32+ characters) in production |
| `DATABASE_URL` | Registration | SQLite file in `registration-app/instance/` |

## 7. Running the Applications

Open two terminals in the repository root with the virtual environment active:

```bash
# Terminal 1: information website → http://127.0.0.1:5050
cd information-app && flask --app app run --port 5050
```

```bash
# Terminal 2: registration website → http://127.0.0.1:5001
cd registration-app && flask --app app run --port 5001
```

Port 5050 avoids the macOS AirPlay Receiver, which uses Flask's default port 5000.

To run an app under gunicorn, as on Azure:

```bash
cd information-app && gunicorn --bind 127.0.0.1:5050 app:app
```

## 8. Database Configuration

| Environment | Database | How it is set up |
|---|---|---|
| Local development | SQLite file `registration-app/instance/registrations.db` (git-ignored) | Created automatically on first start |
| Automated tests | Temporary SQLite files | Created per test; the development database is never used |
| Azure | Azure SQL Database | Schema applied once by an administrator; the app never creates tables in production |

The `registrations` table holds `id`, a unique `reference`, a unique `submission_key`
(SHA-256 of the form token), `first_name`, `last_name`, `email`, `campus`, `school`,
`program` and `created_at` (UTC). Text columns map to `NVARCHAR` on SQL Server.

Scripts in [`database/`](database/):

| Script | Purpose |
|---|---|
| `sqlite-schema.sql` | SQLite schema (used for production-mode tests with SQLite) |
| `azure-sql-schema.sql` | Azure SQL table and constraints; safe to run again |
| `azure-sql-app-user.sql` | Creates a database user for the web app's managed identity and grants `SELECT` and `INSERT` on `dbo.registrations` only |

**Azure SQL and managed identity.** On Azure, the registration app is configured with
`AZURE_SQL_SERVER` and `AZURE_SQL_DATABASE` only. It builds the connection itself:

```text
Driver={ODBC Driver 18 for SQL Server};Server=tcp:<server>.database.windows.net,1433;
Database=<database>;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;
Authentication=ActiveDirectoryMsi
```

`ActiveDirectoryMsi` makes the ODBC driver sign in with the web app's system-assigned
managed identity, so no user name, password or token is stored anywhere. The server
uses Microsoft Entra-only authentication, and the identity's database user can read and
insert registrations but cannot update, delete or change the schema. Server and database
names are validated at startup, so a setting cannot weaken encryption or add connection
options.

To inspect the local database without printing personal data:

```bash
python scripts/inspect_sqlite.py --recent 5
```

## 9. Azure Deployment

Both apps deploy to Azure App Service (Linux) as ZIP packages built from this repository:

```bash
python scripts/package_app.py --output build --zip
# build/wit-information.zip
# build/wit-registration.zip
```

Each archive contains only that app's runtime files (`app.py` and modules,
`requirements.txt`, `templates/`, `static/`) at its root. The script rejects tests,
databases, `.env` files, keys and caches, and prints a SHA-256 for each archive.

The [Azure deployment guide](documentation/azure-deployment.md) covers the full process
with placeholder names: App Service Plan and web apps, Python runtime and gunicorn startup
commands, ZIP deployment, linking the two sites, Azure SQL Database with Microsoft Entra
authentication, the managed identity and its permissions, firewall rules, verification,
troubleshooting and cleanup. Azure resources and suitable permissions on a subscription
are required; GitHub Actions runs tests only and does not deploy.

## 10. Reusable VM Templates

| Template | Image | Authentication |
|---|---|---|
| [`windows-server-2019/azuredeploy.json`](infrastructure/templates/windows-server-2019/azuredeploy.json) | Windows Server 2019 Datacenter, Gen2 | Administrator password (secure parameter) |
| [`ubuntu-2204/azuredeploy.json`](infrastructure/templates/ubuntu-2204/azuredeploy.json) | Ubuntu Server 22.04 LTS, Gen2 | SSH public key only |

Each template creates a VM, its network interface (private IP in an existing subnet given
by `subnetId`), a Guest Attestation extension and, if enabled, an auto-shutdown schedule.
They can be deployed directly or published as Azure Template Specs.

The [template guide](infrastructure/templates/README.md) lists the parameters, network
and permission requirements, deployment commands and a table of every change made to the
Microsoft originals. The original files and the MIT license notice are kept in the same
folder.

## 11. Security Considerations

- Strict Content Security Policy and other security headers on both apps
- CSRF protection, server-side allow-list validation, ORM-only database access
- Session cookies `HttpOnly`, `SameSite=Lax` and `Secure` in production; no personal data
  in URLs; registration pages not cached
- Production refuses to start without a strong `SECRET_KEY` or a database setting; on App
  Service it refuses SQLite and non-HTTPS links; debug mode is always off
- Azure SQL access through a managed identity with `SELECT` and `INSERT` on one table
- Form contents are never logged; database errors log only the error type and SQLSTATE
- VM templates: no public IP, no inbound rules, SSH keys only on Ubuntu, no stored
  credentials
- Repository: `.env` files, keys, databases and local parameter files are git-ignored;
  documentation uses placeholders and fictional test data

Not included: rate limiting, user accounts, an admin interface or email delivery. The
project has not had an independent security assessment. Details:
[documentation/security.md](documentation/security.md).

## 12. Testing

```bash
(cd information-app && pytest)            # information app unit tests
(cd registration-app && pytest)           # registration app unit tests
pytest tests/tools tests/integration      # scripts, packaging, gunicorn integration tests
ruff check . && ruff format --check .
python scripts/sync_design_tokens.py --check
python scripts/validate_arm_templates.py
```

Run each app's tests from its own folder, because both apps have a module named `app`.
The suite has about 300 tests, including integration tests that start each app under
gunicorn from its deployment package and submit registrations over HTTP. GitHub Actions
runs the same checks plus `pip-audit` on every push and pull request to `main` and
`develop`. Details: [documentation/testing.md](documentation/testing.md).

## 13. Project Status and Academic Context

The project is complete. Both web applications and the two VM templates were deployed
and tested in Azure during the project. The Azure resources have since been deleted to
avoid ongoing costs, so the websites are **not** currently live. The repository contains
everything needed to deploy them again.

This is an educational project. WIT is a fictional institution, its programs are
illustrative, and the registration site is not a real admissions system. The repository
is my individual contribution to a group project in a college cloud computing course;
other parts of the group's design are not included.

No license has been chosen for the project code yet; all rights are reserved. The
Microsoft-derived templates remain under the MIT License (see
[THIRD-PARTY-NOTICES.md](infrastructure/templates/THIRD-PARTY-NOTICES.md)).

## 14. Credits and References

- VM templates derived from [Azure Quickstart Templates](https://github.com/Azure/azure-quickstart-templates)
  `vm-simple-windows` and `vm-simple-linux` (MIT License, Copyright (c) 2015 Microsoft
  Azure)
- [Configure a Linux Python app for Azure App Service](https://learn.microsoft.com/azure/app-service/configure-language-python)
- [Deploy files to App Service (ZIP deployment)](https://learn.microsoft.com/azure/app-service/deploy-zip)
- [Connect to Azure SQL Database with a managed identity (Python)](https://learn.microsoft.com/azure/azure-sql/database/azure-sql-python-quickstart)
- [Azure Resource Manager template specs](https://learn.microsoft.com/azure/azure-resource-manager/templates/template-specs)
- [Flask](https://flask.palletsprojects.com/), [SQLAlchemy](https://www.sqlalchemy.org/),
  [gunicorn](https://gunicorn.org/)

| Document | Contents |
|---|---|
| [architecture.md](documentation/architecture.md) | Components, request flow, data model, design decisions |
| [azure-deployment.md](documentation/azure-deployment.md) | Step-by-step Azure App Service and Azure SQL deployment |
| [infrastructure/templates/README.md](infrastructure/templates/README.md) | VM template parameters, deployment, Template Specs, change record |
| [security.md](documentation/security.md) | Application, Azure and repository security controls |
| [testing.md](documentation/testing.md) | Test suites, CI workflow, manual checks |
| [design-guidelines.md](documentation/design-guidelines.md) | Design tokens, components, accessibility |
| [scripts/README.md](scripts/README.md) | Packaging, validation and utility scripts |
