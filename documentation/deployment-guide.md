# Deployment Guide

> **Status:** local development is verified; the Azure steps are an outline, completed and
> verified in Phases 7 and 8.
> Do not run any Azure step until SKUs and costs are approved.

## 1. Local development

Setup, environment variables, startup and test commands are in the
[README](../README.md#getting-started). In short: create `.venv`, install the three
requirements files, then run `flask --app app run --port 5050` in `information-app/` and
`flask --app app run --port 5001` in `registration-app/`, each in its own terminal.

## 2. Azure prerequisites (planned)

- Signed in with `az login` to the Azure for Students subscription
- Region availability and quota checked for Canada Central
- Spending limit and cost estimate reviewed (see `cost-management.md`)

## 3. Web apps and SQL (planned outline)

1. Create `rg-wit-academic` with academic tags
2. Create the Linux App Service Plan `asp-wit-web`
3. Create both web apps (Python runtime), HTTPS only, minimum TLS 1.2
4. Enable a system-assigned managed identity on the registration app
5. Create the SQL server with Microsoft Entra authentication, then the database
6. Restrict SQL network access; apply `database/azure-sql-schema.sql` as the Entra admin
   (the app does not create tables in production); grant the app identity
   `db_datareader`/`db_datawriter`
7. Configure app settings: registration app `APP_ENV=production` (required: without it the
   app runs in development mode), `SECRET_KEY` (at least 32 random characters), `DATABASE_URL`,
   `INFORMATION_APP_URL` = the informational app's `https://` address; informational app
   `REGISTRATION_APP_URL` = the registration app's `https://` address (no hostnames are
   hard-coded in the code)
8. Build the packages with `python scripts/package_app.py --output build --zip` and deploy
   each zip to its own Web App (zip deploy with build automation, so App Service installs
   `requirements.txt`). Deployment root = the contents of the app folder. Startup commands:
   - informational: `gunicorn --bind=0.0.0.0:8000 --timeout 600 app:app`
   - registration: `gunicorn --bind=0.0.0.0:8000 --timeout 600 --workers 2 app:app`

   (Port and worker count to be confirmed on the chosen plan; local ports 5050/5001 do not
   apply on Azure.) Never set `FLASK_DEBUG`.
9. Enable "HTTPS Only" and add HSTS; configure the App Service health check path
10. Run Azure tests A-01 to A-05 in `testing-checklist.md`

Configuration matrix and readiness details:
[ci-deployment-readiness.md](ci-deployment-readiness.md).

## 4. Instructor templates (planned outline)

1. Create `rg-wit-instructor` with IT tags
2. Publish `template-wit-win2019` and `template-wit-ubuntu` as Template Specs
3. Assign an allowed-images policy at the instructor resource group
4. Grant `sg-wit-it-instructors` narrowly scoped deployment rights
5. Run tests A-06 to A-10

## 5. Cleanup

Stop or delete VMs, scale down or delete the App Service Plan and the SQL database
after evidence is captured. Check for leftover disks, public IPs and NICs.
