# Resource Configuration

> **Status:** proposed. No resources have been created. Globally unique names
> (marked †) are proposed until their availability is verified at deployment.

## General

| Setting | Value |
|---|---|
| Primary region | Canada Central |
| Secondary region | Canada East |
| Implementation subscription | Personal Azure Pay-As-You-Go subscription (academic demonstration only; no credit or spending limit, so a budget with alerts is created first: [cost-management.md](cost-management.md)) |
| Production design | Proposed WIT production subscription architecture, unchanged; the personal demonstration subscription does not replace it |
| Currency | CAD |
| Naming format | `<resource-type>-wit-<purpose>[-<suffix>]` |

The names, regions and tags below are used for the academic demonstration in the personal
Pay-As-You-Go subscription and follow the proposed production design.

## Resources

| Resource | Name |
|---|---|
| Academic resource group | `rg-wit-academic` |
| Instructor resource group | `rg-wit-instructor` |
| App Service Plan | `asp-wit-web` |
| Informational web app | `app-wit-information-ll26` † |
| Registration web app | `app-wit-registration-ll26` † |
| SQL server | `sql-wit-registration-ll26` † |
| SQL database | `sqldb-wit-registration` |
| Windows VM | `vm-wit-win2019` |
| Ubuntu VM | `vm-wit-ubuntu` |
| Windows template | `template-wit-win2019` |
| Ubuntu template | `template-wit-ubuntu` |
| Instructor security group | `sg-wit-it-instructors` |
| Authorized test user | `it.instructor01` |
| Unauthorized test user | `business.instructor01` |

## Tags

| Key | Academic resources | IT instructor resources |
|---|---|---|
| Project | WIT | WIT |
| Department | AcademicServices | IT |
| Environment | Demo | Demo |
| CostCenter | ACADEMIC | IT |

Academic resources: App Service Plan, both web apps, SQL server and database.
IT instructor resources: templates, instructor VMs and their disks/NICs.

## Web App configuration (planned)

Values are applied as App Service application settings, which reach the app as
environment variables. None have been created. Full runbook:
[deployment-guide.md](deployment-guide.md).

| Setting | Informational Web App | Registration Web App |
|---|---|---|
| Runtime | Python 3.13, Linux, built-in image | Python 3.13, Linux, built-in image |
| Deployment | ZIP deploy of `build/wit-information.zip` | ZIP deploy of `build/wit-registration.zip` |
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | `true` |
| Startup command | `gunicorn --bind=0.0.0.0 --timeout 600 app:app` | `gunicorn --bind=0.0.0.0 --timeout 600 --workers 2 app:app` |
| `REGISTRATION_APP_URL` | Interim: `https://<information host>/#register`; then `https://<registration host>` | — |
| `APP_ENV` | — | `production` |
| `SECRET_KEY` | — | 64 random hex characters (secret, never printed or committed) |
| `INFORMATION_APP_URL` | — | `https://<information host>` |
| `AZURE_SQL_SERVER` | — | `sql-wit-registration-ll26.database.windows.net` † |
| `AZURE_SQL_DATABASE` | — | `sqldb-wit-registration` |
| Health check path | `/health` | `/health` (`/health/ready` for manual checks) |
| HTTPS only / minimum TLS | On / 1.2 | On / 1.2 |
| FTP/FTPS | Disabled | Disabled |
| Managed identity | Off | System-assigned |
| Access restriction | None | Own IP only until the database setup is verified |

Host names are read from Azure after creation (`az webapp show --query defaultHostName`)
rather than assumed. Nothing in the code hard-codes an Azure host name.

## Azure SQL configuration (planned)

| Setting | Value |
|---|---|
| Authentication | Microsoft Entra only (no SQL logins); the deploying user is the Entra admin |
| App sign-in | Web app's system-assigned managed identity (`Authentication=ActiveDirectoryMsi`) |
| Driver | Microsoft ODBC Driver 18 for SQL Server through pyodbc (presence in App Service to be verified) |
| Encryption | `Encrypt=yes`, `TrustServerCertificate=no`; server minimum TLS 1.2 |
| Firewall | Registration app's possible outbound IPs; temporary admin IP removed after setup; "Allow Azure services" off |
| Schema | `database/azure-sql-schema.sql`, applied once by the Entra admin |
| App permissions | `database/azure-sql-app-user.sql`: `SELECT, INSERT` on `dbo.registrations` only |
| Compute (proposed) | Serverless General Purpose with the free offer and auto-pause, if available on the subscription |

## Approved instructor operating systems

- Windows Server 2019 (Datacenter)
- Ubuntu Server 22.04 LTS

## SKU decisions (pending)

| Resource | Decision |
|---|---|
| App Service Plan | Pending approval: Free (F1) if its limits are acceptable for the demonstration, otherwise Basic (B1); see `cost-management.md` |
| Azure SQL Database | Pending approval: free offer (serverless, auto-pause) if available; otherwise the cheapest priced option |
| Instructor VMs | Pending: smallest available B-series size; auto-shutdown enabled |

## Actual deployed names

Record the final names here after deployment.

| Proposed | Actual | Date verified |
|---|---|---|
| | | |
