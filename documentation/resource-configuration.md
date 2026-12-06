# Resource Configuration

> **Status (read-only inventory, 2026-12-06):** `rg-wit-academic` and its resources below are
> provisioned in Canada East (verification not yet recorded); `rg-wit-instructor` exists and
> is empty; `rg-wit-network`, `vnet-wit-main`, `nsg-wit-instructor` and the instructor VMs do
> not exist yet.

## General

| Setting | Value |
|---|---|
| Demonstration region | **Canada East** (all demonstration resources) |
| Proposed production design | Primary region Canada Central, secondary Canada East (group report; unchanged) |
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

## Instructor VM configuration (Phase 7, templates prepared, not deployed)

Templates: [`infrastructure/templates/`](../infrastructure/templates/); changes and checks:
[template-changes.md](template-changes.md). Resource group `rg-wit-instructor` (Canada East,
IT tags) exists and is empty.

| Setting | Windows (`template-wit-win2019`) | Ubuntu (`template-wit-ubuntu`) |
|---|---|---|
| VM (default name) | `vm-wit-win2019` | `vm-wit-ubuntu` |
| Image | `MicrosoftWindowsServer` / `WindowsServer` / `2019-datacenter-gensecond` (or `2019-datacenter-smalldisk-g2`), latest | `Canonical` / `0001-com-ubuntu-server-jammy` / `22_04-lts-gen2`, latest |
| Default size | `Standard_D2als_v6` (also allowed: `Standard_B2s`, `Standard_B2als_v2`, `Standard_B2s_v2`, which need a request first) | `Standard_D2als_v6` (also allowed: `Standard_B1s`, `Standard_B2ats_v2`, `Standard_B2als_v2`, which need a request first) |
| Sign-in | Local admin, password entered at deployment (secure parameter) | SSH public key only; password authentication disabled |
| OS disk | `<vmName>-osdisk`, Standard SSD (`StandardSSD_LRS`), deleted with the VM | Same |
| Network | NIC `<vmName>-nic` in the existing shared subnet `snet-instructor` (parameter `subnetId`); the template creates no VNet, subnet or NSG | Same |
| Public IP / inbound | None; the shared `nsg-wit-instructor` denies RDP/SSH from the internet and has no allow rule | Same |
| Security | Trusted Launch (Secure Boot, vTPM), Guest Attestation, managed boot diagnostics | Same |
| Auto-shutdown | Optional, off by default (`autoShutdownEnabled`); when on: `shutdown-computevm-<vmName>`, 19:00 Mountain Standard Time (needs `Microsoft.DevTestLab`) | Same |
| Region | Canada East (`canadaeast`); must match the region of `vnet-wit-main` | Same |

### Shared network (WIT V4 group report, extended with the instructor subnet)

Not created yet (read-only check, 2026-12-06). Created once in the portal:
[deployment guide 8.2](deployment-guide.md#82-shared-network-vnet-wit-main-and-snet-instructor-in-the-portal).

| Resource | Value |
|---|---|
| Virtual network | `vnet-wit-main`, `10.100.0.0/16`, in **`rg-wit-network`** (group report; not `rg-wit-instructor`), **Canada East** |
| Subnets (group report) | `GatewaySubnet` `10.100.0.0/27`, `snet-web` `10.100.1.0/24`, `snet-database` `10.100.2.0/24`, `snet-management` `10.100.3.0/24`, `snet-private-endpoints` `10.100.4.0/24` |
| Instructor subnet (new) | **`snet-instructor` `10.100.5.0/24`**, NSG `nsg-wit-instructor`, private subnet off (outbound only through default outbound access), no NAT gateway or route table |
| `nsg-wit-instructor` | Default rules plus `Deny-Internet-RDP-SSH-Inbound` (priority 4000, `Internet` → 22, 3389, Deny); no allow rule |
| Optional | `CanNotDelete` lock on `vnet-wit-main` (approval needed) |

## SKU decisions

| Resource | Decision |
|---|---|
| App Service Plan | **B1 (Basic), Linux**, as provisioned (billed hourly while the plan exists) |
| Azure SQL Database | **Serverless General Purpose (GP_S_Gen5) with the free offer**, exhaustion behaviour **AutoPause**, as provisioned |
| Instructor VMs | Default **`Standard_D2als_v6`** for both templates, subject to the price confirmation in [cost-management.md](cost-management.md#instructor-vm-estimate-standard_d2als_v6-canada-east). The originally proposed `Standard_B2s` / `Standard_B1s` are restricted for the subscription in Canada East. Auto-shutdown optional (off by default) |

## Actual deployed names

Read-only inventory (`az resource list`), 2026-12-06. "Provisioned" means the resource
exists; functional verification is recorded in the testing checklist.

| Proposed | Actual | Region | State |
|---|---|---|---|
| `rg-wit-academic` | `rg-wit-academic` | Canada East | Provisioned |
| `asp-wit-web` | `asp-wit-web` (B1, Linux) | Canada East | Provisioned |
| `app-wit-information-ll26` † | `app-wit-information-ll26` | Canada East | Running, HTTPS only, Python 3.13 |
| `app-wit-registration-ll26` † | `app-wit-registration-ll26` | Canada East | Running, HTTPS only, Python 3.13 |
| `sql-wit-registration-ll26` † | `sql-wit-registration-ll26` | Canada East | Provisioned |
| `sqldb-wit-registration` | `sqldb-wit-registration` (GP_S_Gen5, free offer, AutoPause) | Canada East | Provisioned (paused at the time of the check) |
| `rg-wit-instructor` | `rg-wit-instructor` (IT tags) | Canada East | Provisioned, empty |
| `rg-wit-network`, `vnet-wit-main`, `nsg-wit-instructor` | — | Canada East (planned) | Not created |
| `vm-wit-win2019`, `vm-wit-ubuntu`, Template Specs | — | Canada East (planned) | Not created |
