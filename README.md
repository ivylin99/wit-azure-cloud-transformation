# WIT — Azure-Ready College Web Applications and VM Templates

[![CI](../../actions/workflows/ci.yml/badge.svg?branch=main)](../../actions/workflows/ci.yml?query=branch%3Amain)

A college information website and a student registration website built with Python and
Flask, ready for Azure App Service and Azure SQL Database, plus two reusable ARM templates
for Windows Server 2019 and Ubuntu 22.04 LTS virtual machines.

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

The Western Institute of Technology (WIT) is a fictional college with campuses in
Calgary, Edmonton and Lethbridge.

| Deliverable | Folder | Summary |
|---|---|---|
| Information website | [`information-app/`](information-app/) | College, campus, school and program information, with links to registration |
| Student registration website | [`registration-app/`](registration-app/) | Validated registration form; SQLite locally, Azure SQL Database on Azure |
| Deployment packages | [`scripts/package_app.py`](scripts/package_app.py) | One Azure App Service ZIP per app: `wit-information.zip`, `wit-registration.zip` |
| Instructor VM templates | [`infrastructure/templates/`](infrastructure/templates/) | Customized Microsoft Quickstart ARM templates for Windows Server 2019 and Ubuntu 22.04 LTS |

The two apps are independent: each has its own dependencies, tests and deployment
package, and they link to each other through configurable URLs.

## 2. Features

**Information website**

- Responsive single-page site: About, Campuses, Schools and a registration call-to-action
- Mobile navigation menu; works without JavaScript
- Content kept in one Python module, separate from the templates

**Student registration website**

- Personal details, campus, school and program selection (programs filtered by school),
  and a review step
- Browser validation for convenience, server-side validation as the authority
- Each registration saved in one transaction with a unique reference such as `WIT-7KQ3M9XA`
- Refresh-safe confirmation page; resubmitted or double-clicked forms create one record
- SQLite for local development; Azure SQL Database with a system-assigned **managed
  identity** (no database password) on Azure
- `/health` and `/health/ready` endpoints

**Reusable VM templates**

- Windows Server 2019 Datacenter and Ubuntu Server 22.04 LTS (Gen2, Trusted Launch)
- VM joins an existing subnet; private IP only, no public IP address
- Windows password entered at deployment; Ubuntu SSH public key only
- Deploy directly or publish as Azure Template Specs

## 3. Architecture

```mermaid
flowchart LR
    users([Students and visitors])

    subgraph local [Local development]
        linfo["Information app<br/>Flask"]
        lreg["Registration app<br/>Flask"]
        lite[("SQLite")]
        linfo -. link .-> lreg
        lreg --> lite
    end

    subgraph azure [Azure · resources created separately]
        subgraph plan [Linux App Service Plan]
            ainfo["Information web app"]
            areg["Registration web app<br/>system-assigned managed identity"]
        end
        sqldb[("Azure SQL Database")]
        ainfo -. link .-> areg
        areg -->|"encrypted, Entra token,<br/>no password"| sqldb
    end

    subgraph iac [ARM templates]
        win["Windows Server 2019 VM"]
        ubu["Ubuntu 22.04 LTS VM"]
        subnet["Existing subnet"]
        win --> subnet
        ubu --> subnet
    end

    users -->|HTTPS| ainfo
    users -->|HTTPS| areg
```

The App Service Plan, web apps, SQL server and virtual network are created by hand
(portal or Azure CLI); this repository does not provision the Azure environment
automatically. Details: [architecture.md](documentation/architecture.md).

## 4. Technology Stack

| Area | Technology |
|---|---|
| Backend | Python 3.13, Flask 3.1, gunicorn |
| Frontend | Jinja2, HTML5, CSS, vanilla JavaScript (no frameworks or build step) |
| Database | SQLAlchemy 2; SQLite; Azure SQL Database via pyodbc and ODBC Driver 18 |
| Cloud | Azure App Service (Linux), Azure SQL Database, Azure Virtual Machines |
| Infrastructure as code | ARM templates, Azure Template Specs |
| Quality | Pytest, Ruff, pip-audit, GitHub Actions |

## 5. Repository Structure

```
information-app/            Information website (Flask)
registration-app/           Student registration website (Flask)
database/                   SQLite schema, Azure SQL schema and app permissions
infrastructure/templates/   ARM templates, Microsoft originals, third-party notices
design-system/              Shared CSS tokens and components
scripts/                    Packaging, design sync, template validation, SQLite utilities
tests/                      Gunicorn integration tests and script tests
documentation/              Architecture, Azure deployment, security, testing, design
.github/workflows/ci.yml    Continuous integration
```

## 6. Local Setup

Requires Python 3.13 and Git (commands for macOS or Linux):

```bash
git clone <repository-url> wit-azure-cloud-transformation
cd wit-azure-cloud-transformation
python3.13 -m venv .venv && source .venv/bin/activate
pip install -r information-app/requirements.txt \
            -r registration-app/requirements.txt \
            -r requirements-dev.txt
```

No configuration is needed locally. Optional settings are listed in
[`.env.example`](.env.example).

## 7. Running the Applications

```bash
# Terminal 1: information website → http://127.0.0.1:5050
cd information-app && flask --app app run --port 5050

# Terminal 2: registration website → http://127.0.0.1:5001
cd registration-app && flask --app app run --port 5001
```

## 8. Database Configuration

| Environment | Database | Setup |
|---|---|---|
| Local | SQLite, `registration-app/instance/registrations.db` (git-ignored) | Created on first start |
| Tests | Temporary SQLite files | Created per test |
| Azure | Azure SQL Database | [`database/azure-sql-schema.sql`](database/azure-sql-schema.sql), then [`azure-sql-app-user.sql`](database/azure-sql-app-user.sql) |

On Azure the registration app needs only `AZURE_SQL_SERVER` and `AZURE_SQL_DATABASE`. It
connects with ODBC Driver 18, an encrypted connection and the web app's system-assigned
managed identity. The identity's database user can read and insert registrations only.
Details: [architecture.md](documentation/architecture.md#azure-sql-connection).

## 9. Azure Deployment

```bash
python scripts/package_app.py --output build --zip
# build/wit-information.zip, build/wit-registration.zip (with SHA-256)
```

Each ZIP contains only that app's runtime files and is deployed to its own web app with
`az webapp deploy`. Prebuilt packages are attached to the
[GitHub releases](../../releases). The
[Azure deployment guide](documentation/azure-deployment.md) covers the App Service Plan,
web apps, gunicorn startup, ZIP deployment, Azure SQL Database, managed identity,
permissions, firewall rules, verification and cleanup.

## 10. Reusable VM Templates

| Template | Image | Sign-in |
|---|---|---|
| [`windows-server-2019`](infrastructure/templates/windows-server-2019/) | Windows Server 2019 Datacenter, Gen2 | Administrator password |
| [`ubuntu-2204`](infrastructure/templates/ubuntu-2204/) | Ubuntu Server 22.04 LTS, Gen2 | SSH public key only |

Each template creates a VM, its private network interface in an existing subnet
(`subnetId`), a Guest Attestation extension and an optional auto-shutdown schedule. The
virtual network, NSG, RBAC and Azure Policy are configured separately. Parameters,
deployment commands and the changes from Microsoft's originals:
[template guide](infrastructure/templates/README.md).

## 11. Security Considerations

- Strict Content Security Policy, CSRF protection, server-side allow-list validation,
  ORM-only database access
- Secure session cookies; no personal data in URLs; form contents never logged
- Production refuses unsafe settings (missing secret key, SQLite or `http://` links on
  App Service); debug mode always off
- Password-free Azure SQL access with least-privilege permissions
- VM templates: no public IP, no stored credentials, SSH keys only on Ubuntu

Not included: rate limiting, user accounts or email delivery. Details:
[security.md](documentation/security.md).

## 12. Testing

```bash
(cd information-app && pytest)
(cd registration-app && pytest)
pytest tests/tools tests/integration
ruff check . && ruff format --check .
```

297 automated tests cover both apps, the deployment packages, the ARM template rules and
gunicorn integration (full registration workflow over HTTP). GitHub Actions runs them
with lint, format and dependency checks on every push and pull request. Details:
[testing.md](documentation/testing.md).

## 13. Project Status and Academic Context

The project is complete. During the project:

- both web applications were deployed to Azure App Service;
- student registrations were stored in Azure SQL Database using managed identity
  authentication;
- Windows Server 2019 and Ubuntu 22.04 LTS VMs were deployed from the customized
  templates with a test instructor account.

### Deployment screenshots

Captured while the apps were running on Azure.

**Information website.** The home page served from Azure App Service, with links to the
campuses, schools and student registration.

![WIT information website home page on Azure App Service](documentation/images/information-website-home.png)

**Registration confirmation.** A test registration submitted through the registration
website, with its generated reference number.

![Registration confirmation page showing reference WIT-R3FNP6R8](documentation/images/registration-confirmation.png)

**Stored records in Azure SQL Database.** The same registration (`WIT-R3FNP6R8`) queried in
the Azure portal Query editor, confirming the app wrote to the database through its
managed identity. A personal email address has been blurred.

![Azure SQL Database Query editor listing registration records](documentation/images/azure-sql-registration-records.png)

The Azure resources have since been deleted to avoid ongoing costs, so the websites are
not currently online.

WIT is a fictional institution and the registration site is not a real admissions
system. This repository is my individual contribution to a college cloud computing
course project.

## 14. Credits and References

- VM templates derived from Microsoft's [Azure Quickstart Templates](https://github.com/Azure/azure-quickstart-templates)
  (`vm-simple-windows`, `vm-simple-linux`); see
  [THIRD-PARTY-NOTICES.md](infrastructure/templates/THIRD-PARTY-NOTICES.md)
- Microsoft Learn: [Python on App Service](https://learn.microsoft.com/azure/app-service/configure-language-python),
  [ZIP deployment](https://learn.microsoft.com/azure/app-service/deploy-zip),
  [Azure SQL with Python](https://learn.microsoft.com/azure/azure-sql/database/azure-sql-python-quickstart),
  [Template specs](https://learn.microsoft.com/azure/azure-resource-manager/templates/template-specs)
