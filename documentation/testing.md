# Testing

## Running the tests

From the repository root, with the virtual environment active:

```bash
(cd information-app && pytest)                  # information app unit tests
(cd registration-app && pytest)                 # registration app unit tests
pytest tests/tools                              # scripts: packaging, templates, SQLite utilities
pytest tests/integration                        # gunicorn and HTTP integration tests
ruff check . && ruff format --check .
python scripts/sync_design_tokens.py --check
python scripts/validate_arm_templates.py
pip-audit --strict -r information-app/requirements.txt
pip-audit --strict -r registration-app/requirements.txt
pip-audit --strict -r requirements-dev.txt
```

Each app's tests run from its own folder, because both apps have modules named `app`,
`config` and `content`. Tests use temporary SQLite databases and never touch
`registration-app/instance/registrations.db`.

## Test suites

| Suite | Location | Tests | Covers |
|---|---|---|---|
| Information app | `information-app/tests/` | 27 | Routes, content (campuses, schools, disclaimers), navigation anchors, registration-link configuration and validation, security headers, accessibility markup, static files |
| Registration app | `registration-app/tests/` | 180 | Configuration and production startup checks, validation rules, CSRF, registration flow and confirmation lifetime, duplicate protection (including concurrent saves), database errors and rollback, readiness endpoint, Azure SQL connection string (with a stand-in driver), schema scripts matching the model, security headers and cookies |
| Scripts | `tests/tools/` | 69 | Packaging and ZIP verification, ARM template validator (including deliberate rule violations and unmodified originals), read-only SQLite inspection, SQLite migration utility |
| Integration | `tests/integration/` | 21 | Both apps started with gunicorn from their deployment packages; full HTTP registration workflow in production mode with two workers; six simultaneous copies of one form create one record; unsafe settings stop startup; graceful shutdown; no personal data in logs |

Total: **297 tests**.

The integration tests use only the standard library (`subprocess`, `http.client`,
`sqlite3`). Servers bind to `127.0.0.1` on free ports and are always stopped at the end.

Azure SQL itself cannot be tested locally: the unit tests check the generated connection
string and error handling with a stand-in `pyodbc` module, and the schema scripts are
checked against the model at the DDL level.

## Continuous integration

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on every push and pull
request to `main` or `develop`, and manually:

| Job | Steps |
|---|---|
| Lint, format and design-system sync | `ruff check`, `ruff format --check`, `sync_design_tokens.py --check` |
| Unit tests (one job per app) | Install that app's `requirements.txt` and the dev tools, run `pytest` in the app folder |
| Dependency vulnerability scan | `pip-audit --strict` on all three requirements files |
| Packaging and gunicorn integration tests | Build and verify both ZIP packages, then `pytest tests/tools tests/integration` (after the first two jobs pass) |

The workflow runs on GitHub-hosted Ubuntu runners with Python 3.13, has a read-only
token, and contains no deployment step or Azure credentials.

## Manual browser checks

Both sites were checked in Chrome at 1440, 1280, 768, 390 and 320 px, and with
JavaScript disabled:

- No horizontal overflow; navigation switches between the full bar and the mobile menu
- Mobile menu opens and closes with the keyboard (Escape returns focus)
- Grid layouts, touch targets (44 px minimum), visible focus rings and logical tab order
- Text colour contrast of at least 4.5:1 (computed from the design tokens)
- Registration form: inline validation messages, error summary, program filtering by
  school, review step, confirmation page, resubmission notice
- No console errors

Not tested: Safari, Firefox, real mobile devices, screen readers, 200 % browser zoom and
automated accessibility tools. Full WCAG conformance is not claimed.

## Previous Azure deployment results

During the project, before the Azure resources were deleted:

- both web applications ran on Azure App Service from their ZIP packages;
- registrations were stored in Azure SQL Database through the registration app's
  system-assigned managed identity;
- Windows Server 2019 and Ubuntu 22.04 LTS VMs were deployed from the customized templates
  with a test instructor account.

Azure Policy rejection of non-approved images was not verified. The resources no longer
exist, so these results cannot be re-checked without a new deployment.

## Azure verification checklist

Use after a new deployment (details in [azure-deployment.md](azure-deployment.md#11-verify-health-and-registration-persistence)):

| Check | Expected |
|---|---|
| ODBC Driver 18 available in the App Service image | `pyodbc.drivers()` lists `ODBC Driver 18 for SQL Server` |
| Information site over HTTPS; HTTP redirects | 200; redirect to HTTPS |
| `/health` on both apps; `/health/ready` on the registration app | `ok`; `ready` |
| Links between the two sites | Point to each other's `https://` address |
| Synthetic registration | Confirmation with a `WIT-XXXXXXXX` reference |
| Row in Azure SQL | Matching reference; `created_at` in UTC |
| Resubmission and double-click | One row per form |
| Restart persistence | Rows kept; new registration works |
| App identity permissions | `SELECT` and `INSERT` on `dbo.registrations` only; no password in app settings |
| Database network access | Connection from an unlisted client is refused |
| VM from each template | Private IP in the target subnet, no public IP; Ubuntu reports `passwordauthentication no` |
| Delete a VM | Its NIC and OS disk are removed; the virtual network, subnet and NSG are unchanged |
