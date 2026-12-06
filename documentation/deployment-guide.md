# Deployment Guide

> **Status (2026-12-06):** runbook prepared. A read-only inventory shows that the owner has
> provisioned, in Canada East, `rg-wit-academic` with App Service Plan `asp-wit-web` (**B1**), the web apps `app-wit-information-ll26` and `app-wit-registration-ll26` (running, HTTPS only, Python 3.13), SQL server `sql-wit-registration-ll26` and the serverless database `sqldb-wit-registration` (free offer, AutoPause), plus the empty `rg-wit-instructor`. Their verification (tests A-00 to A-05e in
> [testing-checklist.md](testing-checklist.md)) is not yet recorded, so no Azure step is
> described as verified here. `rg-wit-network`, `vnet-wit-main` and the instructor VMs do
> not exist yet. Do not run a step that creates a resource until its SKU and cost have been
> approved.

Contents:
[1 Local development](#1-local-development) ·
[2 Deployment model](#2-deployment-model) ·
[3 Settings reference](#3-settings-reference) ·
[4 Phase 5: information website](#4-phase-5-information-website) ·
[5 Phase 6: Azure SQL and registration website](#5-phase-6-azure-sql-and-registration-website) ·
[6 If ODBC Driver 18 is missing](#6-if-odbc-driver-18-is-missing) ·
[7 Logs and troubleshooting](#7-logs-and-troubleshooting) ·
[8 Instructor templates](#8-instructor-templates-phase-7) ·
[9 Cleanup](#9-cleanup)

## 1. Local development

Setup, environment variables, startup and test commands are in the
[README](../README.md#getting-started). Local development uses SQLite; no ODBC driver,
SQL Server or Docker is needed on the developer's computer.

## 2. Deployment model

| Decision | Choice |
|---|---|
| Hosting | Azure App Service, **Linux**, built-in (Azure-managed) Python runtime; no custom container |
| Runtime | Python **3.13**: the version tested in CI. Confirm it is offered: `az webapp list-runtimes --os linux --runtime python -o table` (Microsoft's examples already show 3.14) |
| Provisioning | Azure portal or Azure CLI, run by hand |
| Deployment | ZIP deploy with `az webapp deploy` of the archives built by `scripts/package_app.py` |
| Build | Oryx build during deployment (`SCM_DO_BUILD_DURING_DEPLOYMENT=true`): App Service creates the virtual environment and installs `requirements.txt` from the archive root. **ZIP deploy does not build by default**, so this setting is required |
| Server | gunicorn (in each app's `requirements.txt`), started by the startup command below |
| CI/CD | GitHub Actions runs **CI only**. There is no automatic deployment and no Azure credential in GitHub |

Microsoft references: [Configure a Linux Python app](https://learn.microsoft.com/azure/app-service/configure-language-python),
[ZIP deployment](https://learn.microsoft.com/azure/app-service/deploy-zip),
[Health check](https://learn.microsoft.com/azure/app-service/monitor-instances-health-check),
[ODBC Driver: Microsoft Entra authentication](https://learn.microsoft.com/sql/connect/odbc/using-azure-active-directory),
[Python + Azure SQL quickstart](https://learn.microsoft.com/azure/azure-sql/database/azure-sql-python-quickstart).

**Deployment packages** (built locally, git-ignored):

```bash
python scripts/package_app.py --output build --zip
# build/wit-information.zip   app files at the archive root, verified, SHA-256 printed
# build/wit-registration.zip
```

Each archive holds only that app's runtime files (`app.py`, modules, `requirements.txt`,
templates, static assets, shared design CSS) at its root: no tests, databases,
`instance/`, `.env` files, keys, caches or virtual environments. Archives are reproducible:
the same source always gives the same SHA-256.

**Startup commands** (App Service runs gunicorn behind its own front end; port 8000 is
gunicorn's default and what the Python image expects):

| App | Startup command |
|---|---|
| Information | `gunicorn --bind=0.0.0.0 --timeout 600 app:app` |
| Registration | `gunicorn --bind=0.0.0.0 --timeout 600 --workers 2 app:app` |

`--timeout 600` is App Service's own default for Python apps. Two registration workers are
safe because production requires a shared `SECRET_KEY`. On the Free (F1) tier, use one
worker. Never set `FLASK_DEBUG`; the apps force debug mode off anyway.

**Health checks:**

| Endpoint | Meaning | Use |
|---|---|---|
| `/health` (both apps) | The process answers. No database access | App Service **Health check path** |
| `/health/ready` (registration) | `SELECT 1` succeeds on the configured database | Manual verification after deployment and when diagnosing |

`/health/ready` proves basic connectivity only: driver, network, sign-in and database are
working. It does **not** prove that the schema was applied or that the app may insert rows;
a real synthetic registration does that. It is deliberately not the Health check path,
because App Service would otherwise treat a database outage as unhealthy web servers.

## 3. Settings reference

Application settings reach the apps as environment variables. These are the names the code
reads; nothing else is needed.

| Setting | Information app | Registration app |
|---|---|---|
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | `true` |
| `REGISTRATION_APP_URL` | `https://` address of the registration app (see 4.11 for the interim value) | — |
| `APP_ENV` | — | `production` (required) |
| `SECRET_KEY` | — | 64 random hex characters, set without printing it (5.9) |
| `INFORMATION_APP_URL` | — | `https://` address of the information app |
| `AZURE_SQL_SERVER` | — | `<server-name>.database.windows.net` |
| `AZURE_SQL_DATABASE` | — | the database name |
| `DATABASE_URL` | — | **not set on Azure** (local SQLite and tests only) |

Safety checks in the code: on App Service (detected through `WEBSITE_SITE_NAME`, which App
Service sets) both apps refuse to start with a missing or `http://` link setting, and the
registration app refuses SQLite and refuses to start without a database setting. Startup
failures appear in the log stream (section 7).

**Azure SQL connection built by the app** (from `AZURE_SQL_SERVER` and `AZURE_SQL_DATABASE`;
see `registration-app/database.py`):

```text
Driver={ODBC Driver 18 for SQL Server};Server=tcp:<server>.database.windows.net,1433;
Database=<database>;Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;
Authentication=ActiveDirectoryMsi
```

- **Managed identity:** `Authentication=ActiveDirectoryMsi` without a user ID uses the web
  app's **system-assigned** managed identity. The ODBC driver obtains the token itself. This
  is the method Microsoft's Python quickstart recommends for App Service, and it needs no
  extra Python package and no token code. No user name, password or token is stored
  anywhere.
- **Encryption:** `Encrypt=yes` with `TrustServerCertificate=no`. The connection is
  encrypted and the server certificate is validated (Driver 18's default as well, stated
  explicitly here).
- **Input checks:** the server must be a `*.database.windows.net` host name and the database
  name may contain only letters, digits, `-` and `_`. Anything else stops startup, so a
  setting cannot add or weaken connection options.
- **Timeouts:** 30 s sign-in timeout, 30 s query timeout, pooled connections checked before
  use (`pool_pre_ping`) and replaced after 30 minutes.
- **Logging:** errors log the exception type and ODBC SQLSTATE only (for example
  `Readiness check failed (OperationalError, SQLSTATE 28000).`). Users see a generic page;
  the connection string and server name are never shown or logged by the app.
- **Not yet verified in Azure:** that the image provides ODBC Driver 18 and unixODBC, the
  managed-identity sign-in, the firewall rules and the database permissions.

## 4. Phase 5: information website

Shell variables used below (placeholders; the names are the proposed ones from
[resource-configuration.md](resource-configuration.md) and are not yet verified):

```bash
RG=rg-wit-academic
LOCATION=canadaeast   # demonstration region (resources were provisioned in Canada East)
PLAN=asp-wit-web
INFO_APP=app-wit-information-ll26
TAGS="Project=WIT Department=AcademicServices Environment=Demo CostCenter=ACADEMIC"
```

1. **Subscription, budget, region and permissions.**
   The demonstration uses the personal **Pay-As-You-Go** subscription (academic
   demonstration only; the proposed WIT production subscription architecture is
   unchanged). `az login`, then
   `az account show --query "{name:name, state:state}" -o table` and confirm that it is the
   Pay-As-You-Go subscription (`az account set --subscription "<name>"` if not). Check that
   your role on the subscription is Owner or Contributor and whether any Azure Policy
   restricts regions: `az policy assignment list -o table`; Canada East (the demonstration region) must be allowed.
   Pay-As-You-Go has **no credit or spending limit**: before creating any resource, create a
   **budget with email alerts** in the portal (Cost Management → Budgets, scope: the
   subscription), as described in [cost-management.md](cost-management.md). A budget only
   alerts; it does not stop charges. Do not paste subscription or tenant IDs into the
   repository or into screenshots.
2. **Pricing and runtime.** `az webapp list-runtimes --os linux --runtime python -o table`
   must list Python 3.13. Price the plan in the
   [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/) for Canada
   Central, then decide on the tier (see [cost-management.md](cost-management.md)). **Stop
   for approval** before creating a paid plan.
3. **Resource group.**
   `az group create --name $RG --location $LOCATION --tags $TAGS`
4. **Linux App Service Plan** (example with the free tier; replace `F1` with the approved
   SKU):
   `az appservice plan create --name $PLAN --resource-group $RG --location $LOCATION --is-linux --sku F1 --tags $TAGS`
5. **Web App.**
   `az webapp create --name $INFO_APP --resource-group $RG --plan $PLAN --runtime "PYTHON:3.13" --https-only true --tags $TAGS`.
   Then read the real host name; it can differ from `<name>.azurewebsites.net` when unique
   default host names are in use:
   `INFO_HOST=$(az webapp show -g $RG -n $INFO_APP --query defaultHostName -o tsv)`
6. **Python runtime.** Check it:
   `az webapp config show -g $RG -n $INFO_APP --query linuxFxVersion` → `"PYTHON|3.13"`.
7. **Build during deployment.**
   `az webapp config appsettings set -g $RG -n $INFO_APP --settings SCM_DO_BUILD_DURING_DEPLOYMENT=true`
8. **Gunicorn startup, TLS and FTP.**
   `az webapp config set -g $RG -n $INFO_APP --startup-file "gunicorn --bind=0.0.0.0 --timeout 600 app:app" --min-tls-version 1.2 --ftps-state Disabled`
9. **Deploy the package.** Build locally, note the SHA-256 printed for
   `build/wit-information.zip`, then:
   `az webapp deploy -g $RG -n $INFO_APP --src-path build/wit-information.zip --type zip`
10. **HTTPS only.** Check that it is on:
    `az webapp show -g $RG -n $INFO_APP --query httpsOnly` → `true`
    (otherwise `az webapp update -g $RG -n $INFO_APP --https-only true`).
11. **Safe registration link until the registration website exists.** The app refuses to
    start on Azure without an `https://` value, so set one that stays on the information
    site: its own registration section.
    `az webapp config appsettings set -g $RG -n $INFO_APP --settings REGISTRATION_APP_URL="https://$INFO_HOST/#register"`
    This avoids a dead link to an app that does not exist yet. Replace it in step 5.13.
12. **Logs and health check.**
    `az webapp log config -g $RG -n $INFO_APP --docker-container-logging filesystem`, then
    `az webapp log tail -g $RG -n $INFO_APP` (section 7). Deployment (Oryx build) log: portal
    → Deployment Center → Logs. Health check:
    `az webapp config set -g $RG -n $INFO_APP --generic-configurations '{"healthCheckPath": "/health"}'`
    (on Free and single-instance plans it monitors but cannot replace instances).
13. **Verify** (from your computer):

    ```bash
    curl -s -o /dev/null -w "%{http_code}\n" https://$INFO_HOST/            # 200
    curl -s https://$INFO_HOST/health                                       # {"status":"ok"}
    curl -s -o /dev/null -w "%{http_code} %{content_type}\n" https://$INFO_HOST/static/css/style.css
    curl -sI http://$INFO_HOST/ | head -1                                   # 301 to https
    curl -sI https://$INFO_HOST/ | grep -i content-security-policy
    ```

    Then check the page in a browser: navigation, campuses, schools, the "Register" buttons
    pointing to `#register`, the mobile layout and the absence of console errors.
14. **Evidence.** Capture the portal overview (app, plan, region, tags), the runtime and
    startup configuration, the deployment log, the site over HTTPS and `/health`. Before
    committing anything, crop or blur subscription IDs, tenant IDs, e-mail addresses and
    object IDs. Raw screenshots stay in `evidence/raw/` (git-ignored).

## 5. Phase 6: Azure SQL and registration website

Additional variables:

```bash
REG_APP=app-wit-registration-ll26
SQL_SERVER=sql-wit-registration-ll26
SQL_DB=sqldb-wit-registration
```

1. **Registration Web App, restricted.** Create it on the same plan (the plan's tier must
   allow two apps), then allow only your own public IP until step 13. With an Allow rule
   present, all other traffic is denied:

   ```bash
   az webapp create --name $REG_APP --resource-group $RG --plan $PLAN --runtime "PYTHON:3.13" --https-only true --tags $TAGS
   REG_HOST=$(az webapp show -g $RG -n $REG_APP --query defaultHostName -o tsv)
   az webapp config access-restriction add -g $RG -n $REG_APP --rule-name allow-admin-ip \
     --action Allow --ip-address <your-public-ip>/32 --priority 100
   ```

2. **Azure SQL logical server and database.** Use Microsoft Entra-only authentication (no
   SQL logins or passwords) with yourself as the Entra administrator:

   ```bash
   ADMIN_UPN=$(az ad signed-in-user show --query userPrincipalName -o tsv)
   ADMIN_OID=$(az ad signed-in-user show --query id -o tsv)
   az sql server create --name $SQL_SERVER --resource-group $RG --location $LOCATION \
     --enable-ad-only-auth --external-admin-principal-type User \
     --external-admin-name "$ADMIN_UPN" --external-admin-sid "$ADMIN_OID" \
     --minimal-tls-version 1.2 --tags $TAGS
   ```

   Database: the cheapest option to price first is the **Azure SQL Database free offer**
   (serverless, monthly free limits, limited number of free databases per subscription).
   Confirm in the portal that the Pay-As-You-Go subscription is still eligible and that the
   backup options are available before choosing it. Keep the exhaustion behaviour at
   **AutoPause**: on Pay-As-You-Go, the alternative ("continue using the database for
   additional charges") bills the payment method:

   ```bash
   az sql db create --resource-group $RG --server $SQL_SERVER --name $SQL_DB \
     --edition GeneralPurpose --compute-model Serverless --family Gen5 --capacity 1 \
     --use-free-limit true --free-limit-exhaustion-behavior AutoPause --tags $TAGS
   ```

   A paused serverless database needs time to resume. The first request after a pause can
   fail or be slow; the readiness endpoint then returns 503 until it is online.
3. **Network access** (least privilege, no "allow all"):
   - Do **not** enable "Allow Azure services and resources to access this server" (it
     admits every Azure customer's traffic).
   - Allow the registration app's possible outbound addresses:
     `az webapp show -g $RG -n $REG_APP --query possibleOutboundIpAddresses -o tsv`, then one
     `az sql server firewall-rule create -g $RG -s $SQL_SERVER -n app-out-<n> --start-ip-address <ip> --end-ip-address <ip>`
     per address. They change if the plan's tier changes: check again after any scale
     operation.
   - For the administration step only, allow your own IP (`admin-temp`) and delete that
     rule afterwards.
   - Private endpoint and virtual network integration are stronger options for Phase 9
     (they need a paid tier).
4. **Microsoft Entra administration:** set in step 2 (`--enable-ad-only-auth`). Check it in
   the portal under the server's *Microsoft Entra ID* page.
5. **System-assigned managed identity:**
   `az webapp identity assign -g $RG -n $REG_APP`. Do not record the returned principal ID
   in the repository.
6. **Apply the schema as the administrator.** Portal → SQL database → Query editor, sign in
   with Microsoft Entra, paste and run [`database/azure-sql-schema.sql`](../database/azure-sql-schema.sql).
   The script is a single batch and can be run again safely. Its closing SELECT statements
   show the columns and constraints (`PK_registrations`, `UQ_registrations_reference`,
   `UQ_registrations_submission_key`). Azure Cloud Shell `sqlcmd` with Entra sign-in is an
   alternative. Nothing is installed locally.
7. **Database user for the app's identity:** run
   [`database/azure-sql-app-user.sql`](../database/azure-sql-app-user.sql) in the same
   editor, with `<registration-web-app-name>` replaced by `$REG_APP`.
8. **Least-privilege permissions:** the same script grants `SELECT` and `INSERT` on
   `dbo.registrations` only. There is no UPDATE, DELETE, DDL, `db_owner`, `db_datawriter`
   or server role, and the app never runs DDL. Check the result set the script prints.
   Then delete the `admin-temp` firewall rule.
9. **Application settings.** The secret is generated and sent without being printed
   (`--output none` stops the CLI echoing the settings):

   ```bash
   az webapp config appsettings set -g $RG -n $REG_APP --output none --settings \
     APP_ENV=production SCM_DO_BUILD_DURING_DEPLOYMENT=true \
     INFORMATION_APP_URL="https://$INFO_HOST" \
     AZURE_SQL_SERVER="$SQL_SERVER.database.windows.net" AZURE_SQL_DATABASE="$SQL_DB"
   az webapp config appsettings set -g $RG -n $REG_APP --output none --settings \
     SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
   az webapp config set -g $RG -n $REG_APP --min-tls-version 1.2 --ftps-state Disabled \
     --startup-file "gunicorn --bind=0.0.0.0 --timeout 600 --workers 2 app:app"
   ```

   Keep the same `SECRET_KEY` for the life of the app. Changing it signs every visitor
   out of their form session. Key Vault references are a Phase 9 option.
10. **Verify the ODBC driver inside App Service.** This must be done before relying on the
    database. Open an SSH session (portal → Development Tools → SSH, or
    `az webapp ssh -g $RG -n $REG_APP`) and run these **read-only** commands:

    ```bash
    cat /etc/os-release | head -2              # base image
    odbcinst -j                                # unixODBC installed? config file locations
    odbcinst -q -d                             # registered drivers: expect [ODBC Driver 18 for SQL Server]
    cat /etc/odbcinst.ini                      # driver names and library paths
    ls /opt/microsoft/ 2>/dev/null             # msodbcsql18 install folder, if present
    ldconfig -p | grep -E "libodbc\.so|libmsodbcsql"
    ```

    After step 11 (when the app's virtual environment exists), also check that pyodbc
    loads. Oryx's virtual environment is called `antenv`, and its location varies:

    ```bash
    ls -d /home/site/wwwroot/antenv /tmp/*/antenv 2>/dev/null
    <that-path>/bin/python -c "import pyodbc; print(pyodbc.version); print(pyodbc.drivers())"
    ```

    Expected: the list contains `ODBC Driver 18 for SQL Server`. If the driver or unixODBC
    is missing, **stop** and follow [section 6](#6-if-odbc-driver-18-is-missing). Microsoft's
    documentation does not state whether the built-in Python image includes them.
11. **Deploy the package:**
    `az webapp deploy -g $RG -n $REG_APP --src-path build/wit-registration.zip --type zip`
    (the Oryx build installs Flask, SQLAlchemy, gunicorn and pyodbc from Linux wheels).
12. **Verify health and readiness** (from the allowed IP):

    ```bash
    curl -s https://$REG_HOST/health          # {"status":"ok"}
    curl -s https://$REG_HOST/health/ready    # {"status":"ready"}; 503 {"status":"unavailable"} otherwise
    ```

    For a 503, read the log stream: the SQLSTATE shows the cause (section 7).
    Health check path: `az webapp config set -g $RG -n $REG_APP --generic-configurations '{"healthCheckPath": "/health"}'`.
13. **Link the two websites and open the registration site:**

    ```bash
    az webapp config appsettings set -g $RG -n $INFO_APP --settings REGISTRATION_APP_URL="https://$REG_HOST"
    az webapp config access-restriction remove -g $RG -n $REG_APP --rule-name allow-admin-ip
    ```

    Check the header, footer and button links in both directions.
14. **Synthetic registration** in a browser, with clearly fictional data (for example
    `Cloud Tester`, `cloud.tester@example.com`). Expect the confirmation page with a
    `WIT-XXXXXXXX` reference. Never use real personal data.
15. **Cloud persistence:** in the Query editor (as administrator), run
    `SELECT reference, campus, school, program, created_at FROM dbo.registrations ORDER BY id DESC;`.
    The new reference must be there, with `created_at` in UTC (`+00:00`).
16. **Duplicates and restart persistence:**
    - Press Back and submit the same form again. Expect the "Already submitted" notice, the
      same reference and no new row.
    - Double-click Submit, or send two copies of the form quickly. Expect exactly one new
      row (the `UQ_registrations_submission_key` constraint).
    - Run `az webapp restart -g $RG -n $REG_APP`, wait for `/health/ready`, then check that
      the earlier rows are still in Azure SQL and that a new registration still works.
17. **Evidence:** web app configuration (runtime, startup command, settings with values
    hidden), managed identity enabled, SQL server Entra-only authentication, firewall
    rules, schema and permission result sets, health and readiness responses, the
    confirmation page and the query result. Sanitize IDs, e-mail addresses and IP
    addresses before committing anything.

## 6. If ODBC Driver 18 is missing

Do not change the deployment architecture without approval. Options to bring for a
decision:

| Option | What changes | Notes |
|---|---|---|
| A. Custom container with `msodbcsql18` | Dockerfile, container registry, container deployment | Most control; changes the agreed "built-in runtime, no Docker" approach. **Needs approval** |
| B. Microsoft `mssql-python` driver | Code (`mssql+mssqlpython` dialect in SQLAlchemy 2.1) and requirements | GA driver whose pip package brings its own ODBC components and supports `ActiveDirectoryMSI`. Still needs a few system libraries (`libltdl7`, `libkrb5-3`, `libgssapi-krb5-2`); check them with `ldconfig -p`. **Needs approval** and new tests |
| C. Startup script that installs the driver with `apt` | Extra startup script | Runs at every container start, slows startup and depends on package repositories at run time. Not recommended |

## 7. Logs and troubleshooting

| Need | Command or place |
|---|---|
| Live application and gunicorn output | `az webapp log config -g $RG -n <app> --docker-container-logging filesystem`, then `az webapp log tail -g $RG -n <app>` |
| Deployment and Oryx build log | Portal → Deployment Center → Logs → *Running oryx build*; `az webapp log deployment show -g $RG -n <app>` |
| Container shell (read-only checks) | Portal → Development Tools → SSH; `az webapp ssh -g $RG -n <app>` |

| Symptom | Likely cause |
|---|---|
| `No module named flask` at startup | `SCM_DO_BUILD_DURING_DEPLOYMENT` not set before the ZIP deploy |
| `... must be set to an https:// URL on Azure` | Link setting missing or `http://` |
| `No database configured` / `SQLite is not supported on Azure App Service` | `AZURE_SQL_SERVER` / `AZURE_SQL_DATABASE` not set, or `DATABASE_URL` set to SQLite |
| `libodbc.so.2: cannot open shared object file` | unixODBC missing in the image (section 6) |
| Readiness `SQLSTATE 01000` or `IM002` | ODBC Driver 18 not registered or not found (section 6) |
| Readiness `SQLSTATE 28000` (login failed) | Database user for the managed identity missing or created with another name (step 5.7), or identity re-created |
| Readiness `SQLSTATE HYT00` / `08001` | Firewall rule missing for the app's outbound IP, or the serverless database is resuming |
| Registration 503 but readiness 200 | Schema not applied or `INSERT` not granted |

## 8. Instructor templates (Phase 7)

Templates: [`infrastructure/templates/`](../infrastructure/templates/). Changes from the
Microsoft originals, validation results and open points:
[template-changes.md](template-changes.md).

**Status (2026-12-06):** `rg-wit-instructor` exists in Canada East with the IT tags
(created by the project owner) and contains no resources. `rg-wit-network`, `vnet-wit-main` and
`nsg-wit-instructor` do not exist yet. The templates are validated locally only; nothing
below has been executed.

The VM templates do **not** create networks. Each VM's network interface joins the shared
subnet `snet-instructor` (`10.100.5.0/24`) of `vnet-wit-main` (`10.100.0.0/16`, WIT V4
group report), protected by `nsg-wit-instructor`. The subnet is passed to the template as
its resource ID (`subnetId`).

### 8.1 Before publishing or deploying

1. **Validate locally:** `python scripts/validate_arm_templates.py` must print `OK` for
   both templates and for the pair.
2. **Region: Canada East** for the demonstration: `rg-wit-instructor`, `rg-wit-network`,
   `vnet-wit-main` and the VMs (a VM's network interface must be in the same region as its
   VNet). The templates default to `canadaeast`.
3. **Resource providers:** `Microsoft.Compute` and `Microsoft.Network` are registered.
   Auto-shutdown is **off by default** (`autoShutdownEnabled` = `false`), so no other
   provider is needed. To use it, set `autoShutdownEnabled` = `true`; the schedule needs
   `Microsoft.DevTestLab`, which was **NotRegistered** on 2026-12-06 (**Subscriptions →
   (subscription) → Resource providers**; registering is a subscription setting, approval
   needed). Without the schedule, stop (deallocate) the VMs by hand after use.
4. **VM size:** default `Standard_D2als_v6` for both templates (not restricted; family
   quota 10 vCPUs in Canada East; both VMs need 4). The originally proposed
   `Standard_B2s` / `Standard_B1s` are **not available** to this subscription in Canada East
   ([template-changes.md](template-changes.md#image-size-and-quota-checks-read-only-2026-12-06)).
   Re-check just before deploying: `az vm list-skus --location canadaeast --size <size> -o table` (the
   *Restrictions* column must say `None`) and `az vm list-usage --location canadaeast -o table`.
5. **Cost:** confirm the estimate in [cost-management.md](cost-management.md#instructor-vm-estimate-standard_d2als_v6-canada-east)
   (retail list prices: about CAD 0.26/h Windows and 0.13/h Linux for `Standard_D2als_v6`)
   in the [Azure Pricing Calculator](https://azure.microsoft.com/pricing/calculator/) and get
   approval before the first deployment. The Template Specs, the VNet, its subnets and the NSG run nothing.
   Do **not** create a VPN gateway, Azure Bastion, Azure Firewall or DDoS protection: they
   are billed and not part of this phase.

### 8.2 Shared network: `vnet-wit-main` and `snet-instructor` in the portal

Skip the steps for anything that already exists; first check under **Virtual networks** and
**Network security groups**.

**Resource group for the network: `rg-wit-network`** (group report; Canada East). Create it
first if it does not exist (**Resource groups → + Create**, region Canada East, tags
`Project=WIT`, `Department=IT`, `Environment=Demo`, `CostCenter=IT`). Keep `vnet-wit-main` there, **not** in
`rg-wit-instructor`: VM deployments then never
target the network's resource group, and a *complete*-mode deployment in
`rg-wit-instructor` (which deletes resources not in the template) could not remove it.

**A. Network security group `nsg-wit-instructor`**

1. **Network security groups → + Create.** Resource group: `rg-wit-network`.
   Name `nsg-wit-instructor`. Region: **Canada East**. Tags:
   `Project=WIT`, `Department=IT`, `Environment=Demo`, `CostCenter=IT`. **Review + create.**
2. Open it → **Settings → Inbound security rules → + Add**:

   | Field | Value |
   |---|---|
   | Source | Service Tag, `Internet` |
   | Source port ranges | `*` |
   | Destination | Any |
   | Service | Custom |
   | Destination port ranges | `22,3389` |
   | Protocol | Any |
   | Action | **Deny** |
   | Priority | `4000` |
   | Name | `Deny-Internet-RDP-SSH-Inbound` |

   Add **no allow rule**. The default rules stay as they are (they allow traffic inside
   the VNet and deny everything else from outside).

**B. Virtual network `vnet-wit-main` (only if it does not exist)**

1. **Virtual networks → + Create.** Basics: resource group `rg-wit-network`; name
   `vnet-wit-main`; region **Canada East**. Tags as above.
2. **Security** tab: leave Azure Bastion, Azure Firewall and DDoS Network Protection
   **off** (paid services).
3. **IP addresses** tab: set the IPv4 address space to `10.100.0.0/16`. Delete the
   suggested `default` subnet. Add the group report's subnets (empty subnets cost
   nothing): `GatewaySubnet` `10.100.0.0/27` (name exactly as written; choose the *Virtual
   Network Gateway* purpose if asked; no gateway is created), `snet-web` `10.100.1.0/24`,
   `snet-database` `10.100.2.0/24`, `snet-management` `10.100.3.0/24`,
   `snet-private-endpoints` `10.100.4.0/24`, and `snet-instructor` as in C below.
4. **Review + create**, then **Create**.

**C. Subnet `snet-instructor`** (on an existing `vnet-wit-main`: open it →
**Settings → Subnets → + Subnet**)

| Field | Value |
|---|---|
| Name | `snet-instructor` |
| Starting address / size | `10.100.5.0`, `/24` (256 addresses); must not overlap another subnet |
| Network security group | `nsg-wit-instructor` |
| Enable private subnet (no default outbound access) | **Off** for the demonstration, so Windows activation, updates and guest attestation can reach the internet outbound (no public IP, no inbound). On requires a NAT gateway or firewall (paid) for that |
| NAT gateway, route table, service endpoints, delegation | None |

Save. Check that the subnet shows `nsg-wit-instructor` and `10.100.5.0/24`.

**D. Copy the subnet's resource ID** for the templates' `subnetId` parameter: open
`snet-instructor` and copy its **Subnet ID** (or **JSON View** → `id`), or run
`az network vnet subnet show -g rg-wit-network --vnet-name vnet-wit-main -n snet-instructor --query id -o tsv`.
It has the form
`/subscriptions/<subscription-id>/resourceGroups/rg-wit-network/providers/Microsoft.Network/virtualNetworks/vnet-wit-main/subnets/snet-instructor`.
It contains the subscription ID: paste it into the deployment form, but **never commit it**
(use `azuredeploy.parameters.local.json`, which Git ignores, for a local parameter file).

**E. Optional protection (approval needed):** a `CanNotDelete` lock on `vnet-wit-main`
(**Settings → Locks → + Add**) prevents anyone from deleting the shared network by mistake.
It does not affect VM deployments or deletions.

**Why VM deployments cannot change the network:** the templates contain only the VM, its
NIC, the Guest Attestation extension and the shutdown schedule (checked by
`validate_arm_templates.py` and the tests). A deployment changes only resources declared in
the template, and deleting a VM deletes only its own NIC and OS disk (`deleteOption:
Delete`). The subnet and the NSG are referenced, never declared. Deploy in the default
**Incremental** mode only.

### 8.3 Publish the Template Specs in the Azure portal

Repeat for both templates:

| Field | Windows | Ubuntu |
|---|---|---|
| Name | `template-wit-win2019` | `template-wit-ubuntu` |
| Template file | `infrastructure/templates/windows-server-2019/azuredeploy.json` | `infrastructure/templates/ubuntu-2204/azuredeploy.json` |
| Description | Windows Server 2019 Datacenter instructor VM in snet-instructor, no public IP | Ubuntu Server 22.04 LTS instructor VM in snet-instructor, SSH keys only, no public IP |

1. In the portal search bar, open **Template specs** and select **+ Create**.
2. **Basics:** your subscription; resource group **`rg-wit-instructor`**; the name from the
   table; location **Canada East**; version **`1.0`**; the description from the table.
3. **Edit template:** select **Import template** and upload the template file from the
   table, or replace the editor's contents with the file's contents. Upload
   `azuredeploy.json` only, **never** `azuredeploy.original.json` or a parameter file.
   The editor must show no errors.
4. **Tags:** `Project=WIT`, `Department=IT`, `Environment=Demo`, `CostCenter=IT`.
5. **Review + create**, then **Create**.
6. Check: open the Template Spec → **Versions** → `1.0` → **View template**. The
   `metadata.source` block must be present, and the only network resource must be
   `Microsoft.Network/networkInterfaces` (no public IP, VNet or NSG).

Versions cannot be edited. When a template changes: update the file in the repository, run
the validation, then select **Create new version** on the Template Spec (for example
`1.1`), and record the version in [template-changes.md](template-changes.md).

### 8.4 Deploy a VM from a Template Spec (later, separate approval)

Deploying creates billed resources. Do it only after the decisions in 8.1 and once
`snet-instructor` exists.

1. Open the Template Spec → **Deploy** (select the version).
2. Resource group **`rg-wit-instructor`**. Parameters:
   - `vmName`: keep the default for the first VM; use a new name, for example
     `vm-wit-win2019-02`, for every additional VM (the NIC and disk names follow it)
   - `subnetId`: the resource ID copied in 8.2 D
   - `location`: the region of `vnet-wit-main`
   - `adminUsername`: a new name (not `admin`, `administrator` or `root`)
   - Windows `adminPassword`: typed in the secure field, never saved in a file
   - Ubuntu `adminPublicKey`: the contents of your **`.pub`** file only, for example from
     `ssh-keygen -t ed25519 -f ~/.ssh/wit-instructor` → `~/.ssh/wit-instructor.pub`
   - `vmSize`: the approved size from 8.1
3. **Review + create**. Azure validates the template and the parameters here.
4. Verify (tests A-06, A-07, A-10 and A-10a to A-10f in [testing-checklist.md](testing-checklist.md)):
   - VM → **Networking**: private IP in `10.100.5.0/24`; no public IP; effective rules come
     from `nsg-wit-instructor` (no inbound allow rule)
   - VM → **Operations → Run command**: `RunPowerShellScript` with `hostname` (Windows) or
     `RunShellScript` with `hostnamectl; sudo sshd -T | grep -i passwordauthentication`
     (Ubuntu: must print `passwordauthentication no`)
   - VM → **Auto-shutdown**: off by default; if `autoShutdownEnabled` = `true`, enabled at
     19:00 Mountain time
   - Tags on the VM, NIC and schedule; add the tags to `<vmName>-osdisk` by hand
5. Stop (deallocate) the VMs when not in use.

Assigning the allowed-images policy and the scoped RBAC role for `sg-wit-it-instructors`
(including `Microsoft.Network/virtualNetworks/subnets/join/action` on `snet-instructor`)
are later steps (Phase 9) and need separate approval.

### 8.5 Remove a VM

Delete the VM: its NIC and OS disk are deleted with it (`deleteOption: Delete`). Then
delete `shutdown-computevm-<vmName>` if it remains. **Do not** delete `vnet-wit-main`,
its subnets or `nsg-wit-instructor`: they are shared. Check afterwards that `snet-instructor`
and `nsg-wit-instructor` are unchanged. The Template Specs can stay.

## 9. Cleanup

On the Pay-As-You-Go subscription, anything left running is charged to the payment method
on file. The App Service Plan is what costs money on paid tiers. It is billed while it exists, even
when its web apps are stopped. After evidence is captured, delete or scale down the plan,
delete the database (or rely on the free offer's auto-pause), stop and deallocate VMs, and
check for leftover disks, public IPs and NICs. Deleting the resource group removes
everything in it:

```bash
az group delete --name $RG    # asks for confirmation; irreversible
```

Afterwards, check Cost Management for remaining charges over the next days; keep the budget
and its alerts until no further charges appear.
