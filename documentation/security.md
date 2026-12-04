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
| Production refuses to start without `SECRET_KEY` (at least 32 characters) and `DATABASE_URL` | In place (tested) |
| Production never runs DDL (`AUTO_CREATE_TABLES` off); schema applied by script | In place (Phase 3 review fix) |
| ORM-based, parameterized database access (SQLAlchemy) | In place |
| Server-side input validation with allow-listed campus/school/program values | In place (`forms.py`); client-side checks are only a convenience |
| CSRF protection on the registration form (session token, constant-time compare) | In place |
| Generic error pages (no stack traces to users); debug mode off | In place |
| Writes in a transaction (commit or rollback); unique reference with retry | In place |
| No personal data in URLs; confirmation tied to the submitting session (Post/Redirect/Get) | In place |
| No route that lists or retrieves arbitrary registrations | In place (tested) |
| Form contents never logged; failures log only the error type | In place |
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
| Are CSRF tokens unpredictable and validated? | Yes: `secrets.token_urlsafe(32)` (256 bits) per session, kept in the signed session cookie, compared with `hmac.compare_digest` on every POST. The token is not rotated per request. |
| Can the confirmation page be seen by others? | Only by the browser session that submitted the form (the reference is in its signed session cookie). The page stays available in that session until the browser is closed, so a shared computer could show it to the next user. |
| Can repeated submissions create duplicates? | A double click is blocked by JavaScript. Without JavaScript, or after Back and submit, a second record is created with a new reference. No duplicate detection by email exists, by design. |
| Does reference collision handling roll back and retry? | Yes: each attempt runs in its own transaction; an `IntegrityError` rolls it back and a new reference is tried, up to 5 times (tested). Any `IntegrityError` is treated as a collision; other constraints cannot fail for validated input. |
| Can a database failure show a success message? | No: the redirect to the confirmation page happens only after a commit; failures return 503 with "not saved" (tested with a dropped table and a failing commit). |
| Oversized or malformed requests? | Bodies over 16 KB return 413; missing fields, unknown codes and malformed values return 400 with messages; non-POST to `/register` redirects. |
| Session cookie confidentiality | Flask session cookies are signed, not encrypted. They contain only the CSRF token and the last reference, never personal details. |
| Dependencies | OSV database query (2026-12-03) found no known vulnerabilities in the installed versions of Flask, Werkzeug, Jinja2, MarkupSafe, itsdangerous, SQLAlchemy, gunicorn and other packages. `pip-audit` is not installed and was not run. |

## Outstanding production-readiness items

- Rate limiting on `POST /register` (platform or gateway level)
- HTTPS only and HSTS (App Service setting or response header)
- Data retention and deletion rules for registrations
- Monitoring and alerting (Application Insights)
- Optional: clear the confirmation after it is viewed, if shared computers are a concern

## Azure

| Control | Status |
|---|---|
| HTTPS only, TLS 1.2 minimum on web apps | Planned |
| Managed identity to Azure SQL (no SQL password) | Planned |
| Microsoft Entra authentication on SQL server | Planned |
| SQL firewall restricted; no "allow all" rules | Planned |
| Least-privilege database roles for the app identity | Planned |
| Allowed-images policy for instructor VMs | Planned |
| RBAC scoped to `rg-wit-instructor` for `sg-wit-it-instructors` | Planned |
| No public RDP/SSH exposure on instructor VMs | Planned |
| SSH key authentication only for Ubuntu | Planned |
