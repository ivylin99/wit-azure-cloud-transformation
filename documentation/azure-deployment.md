# Azure Deployment Guide

How to deploy the information website, the registration website and its Azure SQL
Database to Azure App Service. The steps use the Azure CLI (`az`) with Bash; every step
can also be done in the Azure portal. Values in `<angle brackets>` are placeholders.

This repository does not create Azure resources by itself. You need an Azure
subscription, permission to create resources in it (Owner or Contributor on the target
resource group, and permission to manage Microsoft Entra administrators on the SQL
server), and an awareness that App Service Plans and databases are billed while they
exist. GitHub Actions only tests the code; deployment is manual.

Contents: [Prerequisites](#prerequisites) ·
[1 App Service Plan](#1-create-a-linux-app-service-plan) ·
[2 Web apps](#2-create-the-two-web-apps) ·
[3 Runtime and startup](#3-configure-the-python-runtime-and-gunicorn) ·
[4 ZIP deployment](#4-deploy-the-zip-packages) ·
[5 Navigation](#5-configure-navigation-between-the-applications) ·
[6 Azure SQL](#6-create-the-azure-sql-database) ·
[7 Managed identity](#7-enable-the-system-assigned-managed-identity) ·
[8 Schema](#8-apply-the-database-schema) ·
[9 Permissions](#9-grant-database-permissions) ·
[10 Network access](#10-configure-database-network-access) ·
[11 Verification](#11-verify-health-and-registration-persistence) ·
[12 Cleanup](#12-delete-the-resources) ·
[Settings reference](#settings-reference) ·
[Troubleshooting](#troubleshooting)

## Prerequisites

1. Azure CLI, signed in: `az login`, then `az account show -o table` to confirm the
   subscription.
2. Python 3.13 and the repository set up as in the [README](../README.md#6-local-setup).
3. A **Cost Management budget with alerts** on the subscription is recommended. A budget
   only alerts; it does not stop charges.
4. Build the deployment packages:

   ```bash
   python scripts/package_app.py --output build --zip
   ```

   This writes `build/wit-information.zip` and `build/wit-registration.zip` (the `build/`
   folder is git-ignored) and prints a SHA-256 for each. Each archive holds one app's
   runtime files at its root: `app.py` and the other modules, `requirements.txt`,
   `templates/` and `static/`. Tests, databases, `instance/`, `.env` files, keys and
   caches are excluded, and the script fails if any are found.

Shell variables used below:

```bash
RG=<resource-group>                 # for example rg-wit-web
LOCATION=<region>                   # for example canadaeast
PLAN=<app-service-plan>             # for example asp-wit-web
INFO_APP=<information-web-app>      # globally unique
REG_APP=<registration-web-app>      # globally unique
SQL_SERVER=<sql-server>             # globally unique
SQL_DB=<database>                   # for example sqldb-wit-registration
TAGS="Project=WIT Environment=Demo"
```

## 1. Create a Linux App Service Plan

```bash
az webapp list-runtimes --os linux -o table | grep -i python   # Python 3.13 must be listed
az group create --name $RG --location $LOCATION --tags $TAGS
az appservice plan create --name $PLAN --resource-group $RG --location $LOCATION \
  --is-linux --sku B1 --tags $TAGS
```

Both apps share this plan. The project used **Basic B1**. Free **F1** can host both apps
for light testing (use one gunicorn worker); a plan is billed for as long as it exists,
even when its apps are stopped.

## 2. Create the two web apps

```bash
az webapp create --name $INFO_APP --resource-group $RG --plan $PLAN \
  --runtime "PYTHON:3.13" --https-only true --tags $TAGS
az webapp create --name $REG_APP --resource-group $RG --plan $PLAN \
  --runtime "PYTHON:3.13" --https-only true --tags $TAGS

INFO_HOST=$(az webapp show -g $RG -n $INFO_APP --query defaultHostName -o tsv)
REG_HOST=$(az webapp show -g $RG -n $REG_APP --query defaultHostName -o tsv)
```

Read the host names from Azure rather than assuming `<name>.azurewebsites.net`: new apps
can receive unique default host names that include a region suffix.

Optional while setting up the database: limit the registration app to your own IP
address, then remove the rule in step 11.

```bash
az webapp config access-restriction add -g $RG -n $REG_APP --rule-name allow-admin-ip \
  --action Allow --ip-address <your-public-ip>/32 --priority 100
```

## 3. Configure the Python runtime and gunicorn

App Service runs gunicorn behind its own HTTPS front end on port 8000. ZIP deployment
installs `requirements.txt` only when the build setting below is on.

```bash
for APP in $INFO_APP $REG_APP; do
  az webapp config appsettings set -g $RG -n $APP --output none \
    --settings SCM_DO_BUILD_DURING_DEPLOYMENT=true
  az webapp config set -g $RG -n $APP --min-tls-version 1.2 --ftps-state Disabled \
    --generic-configurations '{"healthCheckPath": "/health"}'
done

az webapp config set -g $RG -n $INFO_APP \
  --startup-file "gunicorn --bind=0.0.0.0 --timeout 600 app:app"
az webapp config set -g $RG -n $REG_APP \
  --startup-file "gunicorn --bind=0.0.0.0 --timeout 600 --workers 2 app:app"

az webapp config show -g $RG -n $INFO_APP --query linuxFxVersion    # "PYTHON|3.13"
```

Two registration workers are safe because production requires one shared `SECRET_KEY`.
Use one worker on F1. Never set `FLASK_DEBUG`; both apps force debug mode off.

## 4. Deploy the ZIP packages

The apps refuse to start on App Service until their link settings are present, so set
them first. Use the registration site's address directly; it will answer once step 11 is
complete.

```bash
az webapp config appsettings set -g $RG -n $INFO_APP --output none \
  --settings REGISTRATION_APP_URL="https://$REG_HOST"

az webapp deploy -g $RG -n $INFO_APP --src-path build/wit-information.zip --type zip
```

The registration package is deployed after its database settings exist (step 7), because
the app refuses to start without them:

```bash
az webapp deploy -g $RG -n $REG_APP --src-path build/wit-registration.zip --type zip
```

During deployment the Oryx build creates a virtual environment and installs the
archive's `requirements.txt`. The deployment log is in the portal under **Deployment
Center → Logs**.

## 5. Configure navigation between the applications

| Web app | Setting | Value |
|---|---|---|
| Information | `REGISTRATION_APP_URL` | `https://<registration-host>` |
| Registration | `INFORMATION_APP_URL` | `https://<information-host>` |

On App Service both apps require `https://` values and refuse to start otherwise. The
information app's value is set in step 4; the registration app's in step 7.

## 6. Create the Azure SQL Database

Create the logical server with **Microsoft Entra-only authentication** (no SQL logins or
passwords), with yourself as the Entra administrator:

```bash
ADMIN_UPN=$(az ad signed-in-user show --query userPrincipalName -o tsv)
ADMIN_OID=$(az ad signed-in-user show --query id -o tsv)
az sql server create --name $SQL_SERVER --resource-group $RG --location $LOCATION \
  --enable-ad-only-auth --external-admin-principal-type User \
  --external-admin-name "$ADMIN_UPN" --external-admin-sid "$ADMIN_OID" \
  --minimal-tls-version 1.2 --tags $TAGS
```

A serverless database with the Azure SQL Database free offer is enough for this
application. Keep the exhaustion behaviour at **AutoPause**, so the database pauses
instead of billing when the monthly free limits are used up:

```bash
az sql db create --resource-group $RG --server $SQL_SERVER --name $SQL_DB \
  --edition GeneralPurpose --compute-model Serverless --family Gen5 --capacity 1 \
  --use-free-limit true --free-limit-exhaustion-behavior AutoPause --tags $TAGS
```

A paused serverless database takes a short time to resume; the first request after a
pause can fail or be slow.

## 7. Enable the system-assigned managed identity

```bash
az webapp identity assign -g $RG -n $REG_APP --output none
```

The identity's display name is the web app's name; it is used in step 9. Do not record
its principal ID in the repository.

Then configure the registration app. The secret key is generated and sent without being
printed:

```bash
az webapp config appsettings set -g $RG -n $REG_APP --output none --settings \
  APP_ENV=production \
  INFORMATION_APP_URL="https://$INFO_HOST" \
  AZURE_SQL_SERVER="$SQL_SERVER.database.windows.net" \
  AZURE_SQL_DATABASE="$SQL_DB"
az webapp config appsettings set -g $RG -n $REG_APP --output none --settings \
  SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```

Keep the same `SECRET_KEY` for the life of the app; changing it ends every visitor's form
session. Do not set `DATABASE_URL` on Azure. Now deploy `build/wit-registration.zip`
(step 4).

## 8. Apply the database schema

In the portal, open the database → **Query editor**, sign in with Microsoft Entra as the
administrator, then paste and run
[`database/azure-sql-schema.sql`](../database/azure-sql-schema.sql). The script creates
`dbo.registrations` with `PK_registrations`, `UQ_registrations_reference` and
`UQ_registrations_submission_key`; it does nothing if the table already exists. The
registration app never creates or changes tables in production.

The Query editor needs your client IP address in the server firewall (step 10).

## 9. Grant database permissions

Run [`database/azure-sql-app-user.sql`](../database/azure-sql-app-user.sql) in the same
editor, with `<registration-web-app-name>` replaced by the registration web app's name:

```sql
CREATE USER [<registration-web-app-name>] FROM EXTERNAL PROVIDER;
GRANT SELECT, INSERT ON OBJECT::dbo.registrations TO [<registration-web-app-name>];
```

The managed identity becomes a contained database user without a password. It can read
and insert registrations only: no `UPDATE`, `DELETE`, schema changes, `db_owner`,
`db_datawriter` or server roles. The script ends with a query that lists the granted
permissions.

If the managed identity is ever disabled and enabled again, it is a new identity: drop
and re-create the database user.

## 10. Configure database network access

- Do **not** enable *Allow Azure services and resources to access this server*: it admits
  traffic from any Azure customer.
- Allow the registration app's possible outbound addresses, one rule each:

  ```bash
  az webapp show -g $RG -n $REG_APP --query possibleOutboundIpAddresses -o tsv
  az sql server firewall-rule create -g $RG -s $SQL_SERVER -n app-out-<n> \
    --start-ip-address <ip> --end-ip-address <ip>
  ```

  These addresses change if the plan moves to another pricing tier; check them again after
  scaling.
- For administration (steps 8 and 9), add a temporary rule for your own IP address and
  delete it afterwards.

A private endpoint with virtual network integration is a stronger alternative, but needs
additional resources and a plan tier that supports it.

## 11. Verify health and registration persistence

```bash
curl -s https://$INFO_HOST/health              # {"status":"ok"}
curl -s https://$REG_HOST/health               # {"status":"ok"}
curl -s https://$REG_HOST/health/ready         # {"status":"ready"}; 503 {"status":"unavailable"} otherwise
curl -sI http://$INFO_HOST/ | head -1          # redirect to HTTPS
curl -sI https://$INFO_HOST/ | grep -i content-security-policy
```

`/health` (the App Service health check path) only shows that the process answers.
`/health/ready` runs `SELECT 1`, which proves the ODBC driver, firewall, managed-identity
sign-in and database are working, but not that the schema and permissions are correct.

Then, in a browser:

1. Open the information site and follow a **Register** link to the registration site;
   check the links back.
2. Submit a registration with clearly fictional data (for example `Cloud Tester`,
   `cloud.tester@example.com`). Expect a confirmation page with a `WIT-XXXXXXXX`
   reference.
3. In the Query editor, as administrator:

   ```sql
   SELECT reference, campus, school, program, created_at
   FROM dbo.registrations ORDER BY id DESC;
   ```

   The new reference must be listed, with `created_at` in UTC (`+00:00`).
4. Press Back and submit the same form again: expect the original confirmation with an
   "already submitted" notice and no new row.
5. Restart the app (`az webapp restart -g $RG -n $REG_APP`), wait for `/health/ready`, and
   check that the rows are still there and a new registration works.

If you restricted the registration app in step 2, remove the rule now:

```bash
az webapp config access-restriction remove -g $RG -n $REG_APP --rule-name allow-admin-ip
```

## 12. Delete the resources

Everything left in the subscription can be billed. When the deployment is no longer
needed, delete the resource group, which removes the plan, both web apps, the SQL server
and the database:

```bash
az group delete --name $RG     # asks for confirmation; cannot be undone
```

Check Cost Management over the following days for remaining charges.

## Settings reference

Application settings reach the apps as environment variables. These are the only names
the code reads.

| Setting | Information app | Registration app |
|---|---|---|
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` | `true` |
| `REGISTRATION_APP_URL` | `https://<registration-host>` | — |
| `INFORMATION_APP_URL` | — | `https://<information-host>` |
| `APP_ENV` | — | `production` |
| `SECRET_KEY` | — | 64 random hex characters, stored only in App Service |
| `AZURE_SQL_SERVER` | — | `<server>.database.windows.net` |
| `AZURE_SQL_DATABASE` | — | Database name |
| `DATABASE_URL` | — | Not set on Azure (local SQLite only) |

App Service sets `WEBSITE_SITE_NAME` itself. When it is present, both apps refuse missing
or `http://` link settings, and the registration app refuses SQLite. In production the
registration app also refuses to start without a `SECRET_KEY` of at least 32 characters,
with incomplete or conflicting database settings, or with a server name that is not
`*.database.windows.net`. These messages appear in the log stream, never in HTTP
responses.

## Troubleshooting

| Need | Command or place |
|---|---|
| Application and gunicorn output | `az webapp log config -g $RG -n <app> --docker-container-logging filesystem`, then `az webapp log tail -g $RG -n <app>` |
| Deployment (Oryx build) log | Portal → Deployment Center → Logs |
| Shell inside the container | Portal → Development Tools → SSH, or `az webapp ssh -g $RG -n <app>` |

| Symptom | Likely cause |
|---|---|
| `No module named flask` at startup | `SCM_DO_BUILD_DURING_DEPLOYMENT` was not set before the ZIP deployment |
| `... must be set to an https:// URL on Azure` | Link setting missing or `http://` |
| `No database configured` / `SQLite is not supported on Azure App Service` | `AZURE_SQL_SERVER` or `AZURE_SQL_DATABASE` missing, or `DATABASE_URL` set |
| `libodbc.so.2: cannot open shared object file` | unixODBC is not available in the image (see below) |
| Readiness `SQLSTATE IM002` or `01000` | ODBC Driver 18 not found (see below) |
| Readiness `SQLSTATE 28000` (login failed) | Database user for the managed identity missing, misnamed, or the identity was re-created (step 9) |
| Readiness `SQLSTATE HYT00` or `08001` | Firewall rule missing for an outbound IP, or the serverless database is resuming |
| Registration returns 503 while readiness is 200 | Schema not applied or `INSERT` not granted |

**Checking the ODBC driver.** The registration app needs unixODBC and Microsoft ODBC
Driver 18 for SQL Server from the App Service Python image. To check, open an SSH session
and run:

```bash
odbcinst -q -d                      # expect [ODBC Driver 18 for SQL Server]
ls -d /home/site/wwwroot/antenv /tmp/*/antenv 2>/dev/null
<antenv-path>/bin/python -c "import pyodbc; print(pyodbc.drivers())"
```

If a future image no longer includes the driver, the options are a custom container
with `msodbcsql18`, or Microsoft's `mssql-python` driver, which bundles its own ODBC
components. Both require code or deployment changes.

The app logs database failures as the exception type and SQLSTATE only, for example
`Readiness check failed (OperationalError, SQLSTATE 28000).`; connection details and form
data are never logged.
