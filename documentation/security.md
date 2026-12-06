# Security

> Planned controls are marked **Planned**. Controls implemented in code are marked **In place**.

## Repository

| Control | Status |
|---|---|
| `.env`, keys, certificates, local DBs and parameter files git-ignored | In place |
| No subscription IDs, tenant IDs, tokens or passwords committed | In place (checked before each push) |
| Course documents and unsanitized screenshots excluded | In place (`*.pdf`, `*.docx`, `evidence/raw/` ignored) |
| Synthetic test data only | In place |

## Applications

| Control | Status |
|---|---|
| Configuration from environment variables; dev/test/prod separated | In place (`registration-app/config.py`) |
| No secret stored in code: development generates a random key when `SECRET_KEY` is unset | In place (Phase 3 review fix) |
| Production refuses to start without `SECRET_KEY` (at least 32 characters) and a database setting; it never falls back to SQLite | In place (tested) |
| On App Service (`WEBSITE_SITE_NAME` set): SQLite refused; link settings must be explicit `https://` URLs (both apps) | In place (Phase 5 preparation, tested under gunicorn) |
| Azure SQL connection built in code: ODBC Driver 18, `Encrypt=yes`, `TrustServerCertificate=no`, system-assigned managed identity; no user name, password or token stored anywhere; server and database names strictly validated so settings cannot add or weaken connection options | In place in code (Phase 5 preparation, tested with a stand-in driver); **not yet verified in Azure** |
| Database errors logged as exception type and ODBC SQLSTATE only; never connection details, SQL statements or parameters (which would contain form data) | In place (tested) |
| `/health/ready` returns only `ready` / `unavailable`; no database names or error text | In place (tested) |
| Production never runs DDL (`AUTO_CREATE_TABLES` off); schema applied by script | In place (Phase 3 review fix) |
| Debug mode forced off in both apps, even if `FLASK_DEBUG=1` is set (Flask reads it at startup) | In place (Phase 4 fix, tested under gunicorn) |
| Production startup checks verified under gunicorn: unsafe settings stop the server; messages only in the server log | In place (Phase 4, integration tests) |
| ORM-based, parameterized database access (SQLAlchemy) | In place |
| Server-side input validation with allow-listed campus/school/program values | In place (`forms.py`); client-side checks are only a convenience |
| CSRF protection on the registration form (session token, constant-time compare) | In place |
| Generic error pages (no stack traces to users); debug mode off | In place |
| Writes in a transaction (commit or rollback); unique reference with retry; UNIQUE submission key against duplicate forms | In place |
| No personal data in URLs; confirmation tied to the submitting session (Post/Redirect/Get) | In place |
| No route that lists or retrieves arbitrary registrations | In place (tested) |
| Form contents never logged; failures log only the error type (and SQLSTATE) | In place |
| Session cookie `HttpOnly`, `SameSite=Lax`; `Secure` in production | In place |
| Request size limit (16 KB) | In place |
| `Cache-Control: no-store` on registration pages | In place |
| No passwords or sensitive personal data stored | In place (schema design) |
| Security headers (CSP, X-Content-Type-Options, X-Frame-Options, Referrer-Policy) | In place: both apps |
| Strict CSP: scripts and styles only from the site itself; no inline scripts or styles; `form-action 'self'` | In place: both apps |
| Configured cross-site URLs validated (absolute http/https only) | In place: both apps |
| No third-party assets, fonts or trackers | In place: both apps |

Not in this phase (by design): authentication, an admin dashboard and email delivery.

## Review notes (Phase 3, 2026-12-03)

| Question | Finding |
|---|---|
| Are CSRF tokens unpredictable and validated? | Yes: `secrets.token_urlsafe(32)` (256 bits) per session, kept in the signed session cookie, compared in constant time on every POST. The token is not rotated per request. Phase 4 fix: tokens are compared as bytes, so malformed non-ASCII input returns 400 instead of a server error. |
| Can the confirmation page be seen by others? | Only by the browser session that submitted the form (the reference is in its signed session cookie), and since Phase 4 for 30 minutes only. |
| Can repeated submissions create duplicates? | Since Phase 4, a form that was already saved is recognised by its one-time token and leads to the original confirmation. Since the Phase 5 preparation, copies sent at the same moment are stopped by a UNIQUE submission key in the database (see below). No duplicate detection by email exists, by design. |
| Does reference collision handling roll back and retry? | Yes: each attempt runs in its own transaction; an `IntegrityError` rolls it back. If a row with the same submission key exists, the form was already saved and its reference is returned; otherwise a new reference is tried, up to 5 times, then the save fails with 503 (tested, including a NOT NULL violation that must not count as a duplicate). Other database errors are never treated as success. |
| Can a database failure show a success message? | No: the redirect to the confirmation page happens only after a commit; failures return 503 with "not saved" (tested with a dropped table and a failing commit). |
| Oversized or malformed requests? | Bodies over 16 KB return 413; missing fields, unknown codes and malformed values return 400 with messages; non-POST to `/register` redirects. |
| Session cookie confidentiality | Flask session cookies are signed, not encrypted. They contain only the CSRF token and the last reference, never personal details. |
| Dependencies | OSV database query (2026-12-03) found no known vulnerabilities in the installed versions of Flask, Werkzeug, Jinja2, MarkupSafe, itsdangerous, SQLAlchemy, gunicorn and other packages. (At that time pip-audit was not yet installed; it was added in Phase 4.) |

## Supply chain and CI (Phase 4)

| Control | Status |
|---|---|
| `pip-audit --strict` on every requirements file, locally and in CI; an unreachable vulnerability service fails the job | In place (verified on GitHub Actions) |
| Requirement files have upper bounds: no automatic major-version upgrades | In place |
| CI token is read-only (`contents: read`); checkout does not keep credentials; no Azure credentials in CI | In place |
| Only official GitHub actions (`actions/checkout@v7`, `actions/setup-python@v7`) | In place |
| Deployment packages exclude tests, databases, `instance/`, `.env` files, keys and caches (checked by script) | In place |

## Outstanding production-readiness items

- Rate limiting on `POST /register` (App Service or gateway level)
- HSTS header (Phase 9, once HTTPS-only is live; App Service's HTTPS-only redirect is part of the Phase 5 runbook)
- Data retention and deletion rules for registrations; retention of access logs (they
  contain client IP addresses, never form data)
- Monitoring and alerting (Application Insights)
- `SECRET_KEY` as a Key Vault reference instead of a plain app setting (Phase 9)
- Private endpoint or virtual network integration for Azure SQL instead of IP firewall rules
  (Phase 9; needs a paid App Service tier)

## Duplicate-submission protection and confirmation lifetime

**One-time submission token.** Every form carries a second hidden field,
`submission_token`, matched against the signed session cookie:

| Situation | Result |
|---|---|
| New form, valid data | Saved; the token is used up **only after the commit**; 303 to the confirmation |
| Invalid data | 400 with errors; token still valid, so the corrected form can be sent |
| Database failure | 503 "not saved"; token still valid, so the same form can be sent again |
| The same form sent again (Back and submit, a second click, a resent POST) | 303 to the **original** confirmation with the notice "No second registration was created"; nothing saved |
| Missing, unknown, malformed or expired token | 409 "already submitted or out of date"; nothing saved; values and errors shown with a new token, so a deliberate new registration is still possible |

**Confirmation lifetime.** The save time is stored next to the reference in the signed
session cookie. `/confirmation` shows the registration for **30 minutes**
(`CONFIRMATION_LIFETIME`); after that, or if the time is in the future, the server removes
both values from the session and redirects to the form. The browser cannot extend the time,
because the cookie is signed with `SECRET_KEY`.

**Database-level submission key (Phase 5 preparation).** The token lives in the browser's
cookie, so copies of one form that are **in flight at the same moment** all carry the same
unused token and pass the session check (measured in Phase 4: 4 simultaneous copies created
4 records). Each registration now also stores `submission_key`, the SHA-256 of its token
(never the token itself), under a **UNIQUE** constraint in SQLite and Azure SQL:

| Situation | Result |
|---|---|
| First copy | Inserted and committed |
| Any simultaneous copy | The database refuses the insert (`IntegrityError`, rolled back); the app finds the committed row with the same key and answers with a 303 to the **original** confirmation and the "already submitted" notice |
| Reference collision or another constraint failure | No row with this key exists: a new reference is tried, then 503 "not saved". Never reported as success |
| Any other database error | 503 "not saved"; token still valid |

Only the browser session that holds the token can produce its key, so the original
confirmation is shown only to that session; another browser's copy fails the session
token check (409) and reveals nothing. Tested: 8 threads saving with one key against a
SQLite file (one row, one reference), 6 simultaneous HTTP copies to two gunicorn workers
(one row, all redirected to the same confirmation, repeated 8 times), and a copy carrying
the old session cookie (one row, original reference shown).

**Limitations (documented, tested):**

- SQLite serialises writers; Azure SQL's UNIQUE constraint gives the same guarantee with
  concurrent transactions, but that has **not yet been tested on Azure SQL** (runbook
  step 5.16).
- If simultaneous copies of one form carried *different* field values (edited between
  clicks), the first saved copy wins and the others show its confirmation.
- Two forms open in different tabs of the same browser share one token: after one is saved,
  the other is treated as already submitted and leads to the first confirmation, with the
  notice. "Submit another registration" starts a new form.
- A different browser, or the same person later, can always register again; there is no
  duplicate detection by email, by design.
- The lifetime limits what a shared computer shows to the next user, but a session cookie
  copied within those 30 minutes still shows the confirmation (no authentication, by design).

## Azure

| Control | Status |
|---|---|
| HTTPS only, TLS 1.2 minimum, FTP disabled on web apps | Planned (runbook prepared) |
| Managed identity to Azure SQL (no SQL password) | Planned; app code prepared |
| Microsoft Entra-only authentication on SQL server | Planned (runbook prepared) |
| SQL firewall restricted to the app's outbound IPs; no "Allow Azure services" | Planned (runbook prepared) |
| Schema applied by the Entra admin; app identity limited to `SELECT, INSERT` on `dbo.registrations` (`database/azure-sql-app-user.sql`) | Planned (scripts prepared, not executed) |
| Registration app restricted to the administrator's IP until database setup is verified | Planned (runbook prepared) |
| `SECRET_KEY` generated and set without being printed; never committed | Planned (runbook prepared) |
| Allowed-images policy for instructor VMs | Planned |
| RBAC scoped to `rg-wit-instructor` for `sg-wit-it-instructors` | Planned |
| No public RDP/SSH exposure on instructor VMs: no public IP; VMs in the shared `snet-instructor` behind `nsg-wit-instructor` (no inbound allow rule, explicit internet deny for 22/3389) | Templates validated locally; network and NSG not yet created |
| VM templates cannot change the shared network: they create no VNet, subnet or NSG and only reference `snet-instructor` by `subnetId` | In the templates, tested locally |
| SSH key authentication only for Ubuntu (`disablePasswordAuthentication`, no password parameter) | In the template, validated locally; not yet deployed |
| Windows admin password as a `securestring` parameter without default; no credentials or private keys in the repository or parameter files | In the template, validated locally |
| Trusted Launch (Secure Boot, vTPM) and Guest Attestation on instructor VMs; managed boot diagnostics without a storage account | In the templates, validated locally; not yet deployed |
