# Resource Configuration

> **Status:** proposed. No resources have been created. Globally unique names
> (marked †) are proposed until their availability is verified at deployment.

## General

| Setting | Value |
|---|---|
| Primary region | Canada Central |
| Secondary region | Canada East |
| Implementation subscription | Azure for Students |
| Currency | CAD |
| Naming format | `<resource-type>-wit-<purpose>[-<suffix>]` |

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
environment variables. None have been created.

| Setting | Informational Web App | Registration Web App |
|---|---|---|
| Runtime | Python 3.13, Linux | Python 3.13, Linux |
| Deployment root | Contents of `information-app/` | Contents of `registration-app/` |
| Startup command | `gunicorn --bind=0.0.0.0:8000 --timeout 600 app:app` | `gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 app:app` |
| `REGISTRATION_APP_URL` | `https://<registration web app>.azurewebsites.net` | — |
| `APP_ENV` | — | `production` |
| `SECRET_KEY` | — | 64 random hex characters (secret) |
| `DATABASE_URL` | — | Azure SQL, managed identity (Phase 5) |
| `INFORMATION_APP_URL` | — | `https://<informational web app>.azurewebsites.net` |
| Health check path | `/health` | `/health` (or `/health/ready` once added) |
| HTTPS only | On | On |
| Managed identity | Off | System-assigned |

## Approved instructor operating systems

- Windows Server 2019 (Datacenter)
- Ubuntu Server 22.04 LTS

## SKU decisions (pending)

| Resource | Decision |
|---|---|
| App Service Plan | Pending: lowest tier that supports two Linux apps and the demo requirements |
| Azure SQL Database | Pending: serverless or Basic tier with auto-pause where available |
| Instructor VMs | Pending: smallest available B-series size; auto-shutdown enabled |

## Actual deployed names

Record the final names here after deployment.

| Proposed | Actual | Date verified |
|---|---|---|
| | | |
