# Implementation Log

Personal record of work on this workstream. (The official group team log is kept
separately in the shared team document.)

| Date | Duration | Phase | Work completed |
|---|---|---|---|
| 2026-12-03 | — | 1 | Created the independent repository, project structure, local Python environment, skeleton apps, design system draft and initial documentation. No Azure resources created. |
| 2026-12-03 | — | 2 | Built the informational website on branch `feature/phase-2-information-website`: shared design tokens (`design-system/tokens.css` plus sync script), reusable Jinja macros and partials, single-page site (hero, About, Campuses, Schools, Registration CTA, footer), mobile navigation, security headers and validated registration URL. Expanded tests from 2 to 24. Checked layout at 1440/1280/768/390 px in Chrome. Moved the local port to 5050 (macOS AirPlay uses 5000). No Azure resources created. |
| 2026-12-03 | — | 2 | Phase 2 reviewed, committed and merged into `develop` (PR #1). |
| 2026-12-03 | — | 3 | Built the registration website on branch `feature/phase-3-registration-website`: four-step form (personal information, campus, school and program, review), school-filtered program list, client-side and server-side validation, CSRF protection, SQLite persistence in a transaction with a unique reference and retry, Post/Redirect/Get confirmation, generic error pages, security headers. Extracted shared components into `design-system/components.css` and generalized the sync script (information site visually unchanged: 0 computed-style differences). Registration tests grew from 4 to 101. Checked both sites in Chrome at 1440/1280/768/390 px and without JavaScript. No Azure resources created. |
| 2026-12-03 | — | 3 | Full repository review before merging Phase 3 (findings below). Fixed four issues with regression tests (registration tests 101 → 111), rewrote the README, aligned all documentation with the 11-phase roadmap, and re-verified the full workflow in Chrome, with `curl` and with read-only SQLite queries. No Azure resources created. |
| 2026-12-03 | — | 4 | CI and deployment readiness on branch `feature/phase-4-ci-deployment-readiness` GitHub Actions workflow (lint/format/design sync, unit tests per app, pip-audit, packaging and gunicorn integration tests), dependency upper bounds and pip-audit, deployment packaging script, read-only SQLite inspection script, 33 repository-level tests (17 gunicorn integration, 16 tooling); registration tests 111 → 133, debug-mode fix, one-time submission token, 30-minute confirmation lifetime, malformed-token fix, configuration matrix, health-check design and Phase 5 checklist. No Azure resources created. |
| 2026-12-03 | — | 5 (local preparation) | Final local release preparation on branch `feature/phase-5-azure-release-preparation`, after the roadmap was revised to deploy to Azure earlier. Azure SQL support (pyodbc, connection built from `AZURE_SQL_SERVER`/`AZURE_SQL_DATABASE` with ODBC Driver 18, encryption with certificate validation and system-assigned managed identity), database-level duplicate protection (UNIQUE `submission_key`), `/health/ready`, Azure-only startup checks, SQLSTATE-only database error logging, admin schema and least-privilege permission scripts, SQLite migration script (tested on temporary copies only), reproducible named ZIP archives, Azure runbook for Phases 5 and 6, cost and resource planning. Tests: 261 (27 + 180 + 33 tooling + 21 integration). No Azure resources created. |
| 2026-12-04 | — | 5 (local preparation) | Approved. Development database migrated (authorized): backup first, 3 synthetic records preserved, UNIQUE `submission_key` added, integrity ok, second run a no-op, app starts (details in the README). Focused final review of the deployment preparation found no deployment blocker or security defect (below), so no source changed and the ZIP archives kept their SHA-256. All local checks passed again (261 tests, Ruff, format, design sync, pip-audit, secret scan). Committed and merged into `develop` through a pull request after GitHub Actions passed. **Local release preparation complete; Phase 5 Azure setup and deployment not started.** No Azure resources created. |
| 2026-12-04 | — | 5 (planning) | Deployment plan changed to the author's personal Azure **Pay-As-You-Go** subscription instead of Azure for Students (academic demonstration only; proposed WIT production subscription architecture unchanged). Updated the deployment guide, cost management and resource configuration: budget with alerts before any resource, free tiers preferred (F1, Azure SQL free offer with AutoPause), eligibility checked at creation. No Azure resources created. |
| 2026-12-04 | — | 5 (local preparation) | Re-verified the migrated development database (3 records, unique submission keys, `integrity_check` ok, rows identical to the backup), then deleted both temporary SQLite migration backups (git-ignored, never committed). Database unchanged (SHA-256 `ddf8bd97…b381`). |
| 2026-12-06 | — | 7 (local) | Instructor VM templates on branch `feature/phase-7-instructor-vm-templates`. Kept the downloaded Microsoft originals unmodified (byte-identical to upstream `vm-simple-windows` and `vm-simple-linux`, MIT notice added) and created customized `azuredeploy.json` files: Windows Server 2019 Datacenter Gen2 / Ubuntu 22.04 LTS Gen2, no public IP, no inbound allow rule, SSH keys only for Ubuntu, secure Windows password parameter, Standard SSD, names derived from `vmName`, non-overlapping address spaces, tags, auto-shutdown, Canada East default, no storage account or data disk. Offline validator script and tests; property names checked against the published ARM schemas. Read-only CLI checks: images exist; proposed sizes `Standard_B2s`/`Standard_B1s` are restricted for the subscription in Canada East (open decision); `Microsoft.DevTestLab` not registered. Portal Template Spec instructions in the deployment guide. Revised the same day to the WIT V4 group report network: no per-VM VNets; both templates join the shared `snet-instructor` (`10.100.5.0/24`, `nsg-wit-instructor`) in `vnet-wit-main` through a `subnetId` parameter, with portal instructions for the network (tooling tests 69, total 297). Moved the placeholder `arm-templates/` READMEs into `infrastructure/templates/`. No Azure resources created or changed. |
| 2026-12-06 | — | 7 (local) | Final template adjustments: Canada East for the demonstration, shared network in `rg-wit-network`, default size `Standard_D2als_v6` for both templates (retail estimate recorded in cost-management.md; price confirmation pending), auto-shutdown optional and off by default. Read-only Azure inventory recorded: `rg-wit-academic` (B1 plan, both web apps running, SQL server, serverless database with free offer and AutoPause) and the empty `rg-wit-instructor`, all in Canada East; their verification is not yet recorded. Template tests and validation only (36 tests, validator OK). No Azure resources created. |

## Phase 3 review findings (2026-12-03)

Severity: **Critical** (exploitable or data loss now), **High** (breaks deployment or a
core promise), **Medium** (security or correctness risk under realistic misconfiguration),
**Low** (minor, documentation or hardening).

| # | Severity | Finding | Resolution |
|---|---|---|---|
| 1 | High | Production ran `CREATE TABLE` at startup. On Azure SQL the app identity will have data permissions only, so startup could fail, and schema changes should not happen implicitly | Fixed: `AUTO_CREATE_TABLES` is off in production; schema applied by script. Regression test |
| 2 | Medium | Development used a fixed fallback `SECRET_KEY` from the code. If deployed without `APP_ENV=production`, anyone could forge session cookies | Fixed: random key per process when unset; production also requires 32+ characters. Regression tests |
| 3 | Medium | Text columns used `String`, which compiles to `VARCHAR` on SQL Server and cannot hold every Unicode name | Fixed: `Unicode` columns (`NVARCHAR`); DDL and schema-script consistency tests |
| 4 | Medium | README told users to `cp .env.example .env`, but nothing loads `.env`; the example also contained a placeholder secret | Fixed: documented `set -a; source .env; set +a`; secret commented out |
| 5 | Low | The environment-variable test patched the config class instead of reading the environment | Fixed: the test reloads the config module with the variable set |
| 6 | Low | Outdated text: model docstring, "DRAFT (Phase 1)" schema headers, `scripts/README.md` said "planned" although the sync script exists, phase numbers in comments | Fixed |
| 7 | Low | Resubmitting the form (Back and submit, or without JavaScript) creates a second record with a new reference | Documented; no duplicate detection by design |
| 8 | Low | No rate limiting and no HSTS header | Documented as outstanding production items (platform level, Phase 9 in the revised roadmap) |
| 9 | Low | Confirmation stays viewable in the submitting browser session until it closes (shared computers) | Documented |
| 10 | Low | CSP and URL validation code exists in both apps | Accepted: the apps are deployed independently and share no runtime code |

No Critical findings. Dependency check: no known vulnerabilities (OSV query); `pip-audit`
not installed. Not tested: Safari, Firefox, real devices, screen readers, real 200 % zoom,
axe/Lighthouse.

## Phase 4 findings (2026-12-03)

| # | Severity | Finding | Resolution |
|---|---|---|---|
| 1 | Medium | Flask reads `FLASK_DEBUG` when an app is created, so `FLASK_DEBUG=1` in App Service settings would have enabled debug mode under gunicorn (exceptions propagated, templates reloaded) | Fixed: both app factories force `DEBUG = False`; `flask run` still honours `FLASK_DEBUG` locally. Unit and gunicorn regression tests |
| 2 | Low | Requirement files had no upper bounds (a new major version could be installed automatically) and Ruff was unpinned (new rules could change CI results) | Fixed: `<next major>` bounds; Ruff `~=0.17.6`; pip-audit added |
| 3 | Low | Development mode generates a random key per process, so it must not run with several gunicorn workers | Documented; production requires a shared `SECRET_KEY` |
| 4 | Info | `/health` proves liveness only, not database connectivity | Documented; `/health/ready` recommended for Phase 5 |
| 5 | Info | Duplicate submissions and confirmation lifetime | Implemented after approval: one-time submission token (consumed only after commit) and a 30-minute server-enforced confirmation lifetime |
| 6 | Medium | A malformed (non-ASCII) CSRF token made `hmac.compare_digest` raise `TypeError`, giving HTTP 500 and a logged traceback (present since Phase 3) | Fixed: tokens compared as bytes (400/409). Regression tests |
| 7 | Info | Duplicate protection is per browser session: simultaneous in-flight copies of one form are all saved (measured 4 of 4) | Documented; resolved in the Phase 5 preparation with a UNIQUE database submission key (finding P5-1 below) |

First GitHub Actions run (2026-12-04 UTC, pull request #3, run 47264547741): all five jobs
passed with no failures to fix. The README CI badge was added afterwards.

## Revised roadmap (2026-12-03)

The roadmap was reordered to reach a real Azure deployment sooner: 5 final local
preparation, Azure setup and information website deployment; 6 Azure SQL and registration
website; 7 instructor VM templates and deployments; 8 cloud integration and functional
verification; 9 security, governance, backup and recovery; 10 documentation, video and
cleanup; 11 GitHub portfolio and LinkedIn. Decisions: SQLite stays for local development
and tests; no local ODBC driver, SQL Server or Docker; ODBC driver availability and
database connectivity are verified inside App Service; the synthetic SQLite records are
not migrated to Azure SQL; built-in Python hosting with Portal/CLI provisioning and manual
ZIP deployment; GitHub Actions remains CI only.

## Phase 5 local preparation findings (2026-12-03)

| # | Severity | Finding | Resolution |
|---|---|---|---|
| P5-1 | Medium | Simultaneous copies of one form were all saved (Phase 4 finding 7) | Fixed: UNIQUE `submission_key` (SHA-256 of the one-time token) in the model and both schemas; an `IntegrityError` is a duplicate only if a committed row with that key exists. Concurrency tests at unit and gunicorn level: exactly one row |
| P5-2 | Medium | ZIP deployment does not install `requirements.txt` unless `SCM_DO_BUILD_DURING_DEPLOYMENT=true` is set; the earlier outline did not name the setting | Runbook and settings reference set it on both apps |
| P5-3 | Medium | Missing link settings on Azure would silently fall back to `http://127.0.0.1` links; a SQLite `DATABASE_URL` would silently store data inside App Service storage | Fixed: on App Service (`WEBSITE_SITE_NAME`) the apps require explicit `https://` link settings and refuse SQLite. Tests |
| P5-4 | Medium | The planned Azure SQL configuration relied on a hand-encoded `DATABASE_URL`, easy to get wrong or to weaken (`TrustServerCertificate=yes`) | Fixed: the URL is built in code from two validated settings; encryption, certificate validation and managed identity are fixed |
| P5-5 | Low | Logging only the exception type would make Azure SQL connection problems hard to diagnose | Fixed: the ODBC SQLSTATE is logged as well; never the message, SQL or parameters |
| P5-6 | Low | The confirmation page returned the generic 500 page when the database failed | Fixed: database errors return a generic 503 page |
| P5-7 | Low | Planned grants (`db_datareader` + `db_datawriter`) allowed UPDATE and DELETE on every table | Fixed: `azure-sql-app-user.sql` grants `SELECT, INSERT` on `dbo.registrations` only |
| P5-8 | Low | `GO` separators may not run in the portal Query editor | Removed: both T-SQL scripts are single batches |
| P5-9 | Info | Microsoft documentation does not state whether the App Service Python image contains ODBC Driver 18 and unixODBC; the pyodbc Linux wheel needs both from the host | Marked as unverified; read-only check commands and alternatives (approval required) in the deployment guide |
| P5-10 | Info | The local development database has no `submission_key` column | Startup stops with instructions; migration script tested on temporary copies first. Migrated on 2026-12-04 after approval (backup first; 3 records preserved) |

## Final review of the deployment preparation (2026-12-04)

Focused review before committing; no deployment blocker or security defect found, so no source changed.

| Area | Result |
|---|---|
| Azure environment detection | `WEBSITE_SITE_NAME`; on App Service, SQLite is refused and both link settings must be `https://` |
| Production configuration | Missing `SECRET_KEY` (or < 32 characters), missing database settings, partial or mixed Azure SQL settings all stop startup; debug forced off; secure session cookie |
| Managed identity, encryption | Connection string built in code from validated host and database names: `Authentication=ActiveDirectoryMsi`, `Encrypt=yes`, `TrustServerCertificate=no`, no password |
| Pooling and timeouts | 30 s sign-in, 30 s statement timeout, pre-ping, 30-minute recycle, 10 s pool wait |
| SQLSTATE logging | Type and SQLSTATE only; never messages, SQL or parameters |
| Duplicate protection, rollback | UNIQUE `submission_key` and `reference`; each attempt in its own transaction, rolled back on error; a duplicate is reported only when a committed row with the key exists |
| Readiness | `/health/ready` runs `SELECT 1`, 503 on failure; `/health` stays liveness only |
| Least privilege | `SELECT, INSERT` on `dbo.registrations` only. SQLAlchemy's SQL Server connection setup (version, default schema, isolation-level query on the session's own row) needs no further permission |
| Schema initialization | Admin-only, idempotent single-batch script; matches the model's SQL Server DDL (`DATETIMEOFFSET`, `NVARCHAR`, both UNIQUE constraints) |
| Packaging | Rebuilt archives are byte-identical; `app.py` and `requirements.txt` at the root; no databases, backups, env files, tests or evidence |


## Phase 7 findings (2026-12-06)

| # | Severity | Finding | Resolution |
|---|---|---|---|
| P7-1 | High | Both Microsoft templates create a public IP and allow RDP (Windows) or SSH (Ubuntu) from any source | Removed the public IP and the allow rules; explicit internet deny for 22/3389 |
| P7-2 | High | The Ubuntu original defaults to **password** authentication | Password option removed; SSH public key required; `disablePasswordAuthentication: true` |
| P7-3 | Medium | Proposed sizes `Standard_B2s` and `Standard_B1s` are `NotAvailableForSubscription` in Canada East (and Canada Central); B-series v2 families have 0 vCPU quota | Resolved (2026-12-06): default `Standard_D2als_v6` for both templates (available, quota 10 vCPUs), subject to confirming the estimated price (cost-management.md); B-series kept as allowed values |
| P7-4 | Medium | Fixed network names in the originals (`MyVNET`, `default-NSG`, `vNet`, …) collide on a second deployment; each template creating its own VNet also diverges from the group report's network | Revised (2026-12-06): templates create no VNet, subnet or NSG; the NIC joins the shared `snet-instructor` (`10.100.5.0/24`, `nsg-wit-instructor`) of `vnet-wit-main` through the required `subnetId` parameter; VM and NIC names derive from `vmName` |
| P7-9 | Medium | `rg-wit-network`, `vnet-wit-main` and `nsg-wit-instructor` do not exist yet; a NIC must be in its VNet's region | **Open:** create them in the portal (deployment guide 8.2) in Canada East, in `rg-wit-network` |
| P7-5 | Low | The Windows original adds a 1,023 GB data disk and a boot-diagnostics storage account; the Ubuntu original uses a Standard HDD OS disk | Data disk and storage account removed (managed boot diagnostics); Standard SSD for both |
| P7-6 | Low | `Microsoft.DevTestLab` (auto-shutdown schedule) is not registered on the subscription | Resolved: `autoShutdownEnabled` defaults to `false`; the schedule stays available when the provider is registered (approval needed) |
| P7-7 | Info | Implicitly created OS disks do not inherit the VM's tags | Documented; tag the disk after deployment or with a later tag policy (Phase 9) |
| P7-8 | Info | No interactive access path without a public IP | Run Command for verification; Bastion/VPN are paid and not included |
