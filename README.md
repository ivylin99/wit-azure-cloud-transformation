# WIT Azure Cloud Transformation: Web, Database and VM Templates

Azure-based college cloud transformation project featuring web applications,
Azure SQL Database, infrastructure automation, identity management and cloud security.

> **Project status: Phase 1 (initialization).** The repository structure, local
> environment, skeleton applications and documentation are in place. **No Azure
> resources have been deployed yet.** Each section below marks what is
> *implemented*, *planned* or *verified*.

## Overview

The Western Institute of Technology (WIT) is a fictional polytechnic college with a
Calgary data centre and branch campuses in Edmonton and Lethbridge. The college is
moving to a hybrid Azure environment with centralized identity, secure connectivity,
cloud applications, backup and cost control.

## Academic and portfolio context

This work comes from a four-person group project in a college cloud computing course.
**This repository contains only my individual workstream.** Identity, networking,
storage, the grading application, AKS and group-wide monitoring were delivered by
other team members and are not included here. The course brief, the group report
and team information are not published in this repository.

## My scope

| Area | Status |
|---|---|
| Informational website (Flask) | Skeleton |
| Student registration website (Flask + SQLAlchemy) | Skeleton |
| Azure SQL Database schema and managed-identity access | Draft schema |
| Windows Server 2019 instructor VM template | Planned |
| Ubuntu Server 22.04 LTS instructor VM template | Planned |
| Instructor self-service deployment (Template Specs, RBAC, Azure Policy) | Planned |
| Security, backup, testing and documentation for the above | In progress |

## Architecture

Two independently deployable Flask apps run on one Linux App Service Plan. The
registration app connects to Azure SQL Database through a managed identity. Instructor
VMs deploy from Microsoft-derived ARM templates, restricted by Azure Policy and
scoped RBAC. See [documentation/architecture.md](documentation/architecture.md).

## Technology stack

Python 3.13 · Flask · SQLAlchemy 2 · SQLite (local) · Azure SQL Database · pyodbc
(planned) · HTML5 / CSS3 / vanilla JavaScript · Azure App Service for Linux ·
ARM templates and Template Specs · Pytest · Ruff · GitHub Actions (planned)

## Repository layout

```
information-app/     Informational website (independent Flask app)
registration-app/    Student registration app (independent Flask app)
database/            SQLite and Azure SQL schemas
arm-templates/       Instructor VM templates (Windows Server 2019, Ubuntu 22.04)
scripts/             Azure CLI helper scripts (planned)
documentation/       Architecture, security, testing, cost and design docs
evidence/            Sanitized screenshots and test evidence
```

## Application features

| Feature | Status |
|---|---|
| Responsive college portal with campus and school cards | Planned |
| Registration form with client-side and server-side validation | Planned |
| Persistence to SQLite locally and Azure SQL in the cloud | Planned (model drafted) |
| Generated registration reference and confirmation page | Planned |
| Health endpoint (`/health`) on both apps | Implemented |
| Environment-based configuration (development / testing / production) | Implemented |

## Local development

Requires Python 3.13.

```bash
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r information-app/requirements.txt -r registration-app/requirements.txt -r requirements-dev.txt
cp .env.example .env

(cd information-app && flask --app app run --port 5000)    # http://127.0.0.1:5000
(cd registration-app && flask --app app run --port 5001)   # http://127.0.0.1:5001
```

## Azure deployment

Planned. See [documentation/deployment-guide.md](documentation/deployment-guide.md)
and [documentation/resource-configuration.md](documentation/resource-configuration.md).
Region: Canada Central (secondary Canada East).

## Infrastructure as Code

Planned: Microsoft-derived ARM templates for the two approved instructor images,
published as Template Specs. Every change from the original Microsoft source is
recorded in [documentation/template-changes.md](documentation/template-changes.md).

## Security

Secrets are never committed. Configuration comes from environment variables, the
database is accessed through managed identity and an ORM, and instructor deployments
are restricted by policy and least-privilege RBAC. See
[documentation/security.md](documentation/security.md).

## Testing

```bash
(cd information-app && pytest)
(cd registration-app && pytest)
ruff check . && ruff format --check .
```

Smoke tests run locally. The full test plan, including Azure tests, is in
[documentation/testing-checklist.md](documentation/testing-checklist.md).

## Cost management

Built on an Azure for Students subscription with lowest-viable SKUs, auto-shutdown
and prompt cleanup. No costs have been incurred yet. See
[documentation/cost-management.md](documentation/cost-management.md).

## Screenshots and demonstration

To be added after deployment. Only sanitized evidence is published (see
[evidence/README.md](evidence/README.md)).

## Lessons learned

To be written at the end of the project.

## Future improvements

- GitHub Actions CI (Ruff and Pytest) once the application code is complete
- Bicep versions of the ARM templates
- Private endpoint for Azure SQL
- Application Insights for both web apps

## License

No license yet. All rights reserved until publication of this academic work is confirmed.
