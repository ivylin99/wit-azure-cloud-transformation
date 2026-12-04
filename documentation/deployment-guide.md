# Deployment Guide

> **Status:** outline. Steps will be completed and verified in later phases.
> Do not run any Azure step until SKUs and costs are approved.

## 1. Local development

```bash
cd WIT-Cloud-Project
python3.13 -m venv .venv
source .venv/bin/activate
pip install -r information-app/requirements.txt -r registration-app/requirements.txt -r requirements-dev.txt
cp .env.example .env          # edit local values

# Run each app in its own terminal
(cd information-app && flask --app app run --port 5050)   # 5000 is used by macOS AirPlay
(cd registration-app && flask --app app run --port 5001)

# Tests (run per app: both apps have a module named `app`)
(cd information-app && pytest)
(cd registration-app && pytest)
ruff check . && ruff format --check .
python scripts/sync_design_tokens.py --check
```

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
6. Restrict SQL network access; grant the app identity `db_datareader`/`db_datawriter`
7. Configure app settings: registration app `APP_ENV`, `SECRET_KEY`, `DATABASE_URL`;
   informational app `REGISTRATION_APP_URL` = the registration app's `https://` address
8. Deploy each app independently (zip deploy); startup command `gunicorn app:app`
9. Run Azure tests A-01 to A-05 in `testing-checklist.md`

## 4. Instructor templates (planned outline)

1. Create `rg-wit-instructor` with IT tags
2. Publish `template-wit-win2019` and `template-wit-ubuntu` as Template Specs
3. Assign an allowed-images policy at the instructor resource group
4. Grant `sg-wit-it-instructors` narrowly scoped deployment rights
5. Run tests A-06 to A-10

## 5. Cleanup

Stop or delete VMs, scale down or delete the App Service Plan and the SQL database
after evidence is captured. Check for leftover disks, public IPs and NICs.
