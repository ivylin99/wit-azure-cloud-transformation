# Deployment Guide

> **Status:** runbook prepared, **not executed**. No Azure resource exists and nothing has
> been deployed. Packages, configuration and tests are verified **locally only**; every
> Azure step below still has to be carried out and verified in Azure.
> Do not run a step that creates a resource until its SKU and cost have been approved.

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
LOCATION=canadacentral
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
   restricts regions: `az policy assignment list -o table`; Canada Central must be allowed.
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

1. Create `rg-wit-instructor` with IT tags
2. Publish `template-wit-win2019` and `template-wit-ubuntu` as Template Specs
3. Assign an allowed-images policy at the instructor resource group
4. Grant `sg-wit-it-instructors` narrowly scoped deployment rights
5. Run tests A-06 to A-10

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
