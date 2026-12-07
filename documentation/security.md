# Security

## Applications

| Area | Control |
|---|---|
| Configuration | Settings come from environment variables; development, testing and production are separate configurations (`registration-app/config.py`). No secret is stored in code: development generates a random key when `SECRET_KEY` is unset |
| Production startup checks | The registration app refuses to start without a `SECRET_KEY` of at least 32 characters or without a database setting, and never falls back to SQLite. On App Service (`WEBSITE_SITE_NAME` set) both apps refuse missing or `http://` link settings and the registration app refuses SQLite |
| Debug mode | Forced off in both app factories, even if `FLASK_DEBUG=1` is set |
| Headers | Content Security Policy (own origin only, no inline scripts or styles, `form-action 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy` |
| Third-party content | None: no external scripts, fonts or trackers |
| CSRF | Random per-session token (`secrets.token_urlsafe(32)`) in the signed session cookie, compared in constant time on every POST |
| Input validation | Server-side, with allow-listed campus, school and program codes and length limits matching the database columns; browser checks are a convenience only |
| Output and queries | Jinja2 escaping; all database access through the SQLAlchemy ORM (parameterized) |
| Transactions | Each save commits or rolls back completely; the confirmation is shown only after a commit |
| Sessions | Cookie `HttpOnly`, `SameSite=Lax`, and `Secure` in production. Flask session cookies are signed, not encrypted; they hold only tokens, the last reference and its save time, never personal details |
| Data exposure | No personal data in URLs; the confirmation page is limited to the submitting session for 30 minutes; no route lists or retrieves arbitrary registrations; registration pages send `Cache-Control: no-store` |
| Request limits | 16 KB maximum request body (413 above it) |
| Errors and logging | Generic error pages without stack traces. Form contents are never logged; database errors log only the exception type and ODBC SQLSTATE; `/health/ready` returns only `ready` or `unavailable` |
| Stored data | Names, email, campus, school, program and timestamp only; no passwords or sensitive identifiers |

## Azure deployment

These controls are applied while following the
[Azure deployment guide](azure-deployment.md); they are not created by this repository.

| Control | How |
|---|---|
| HTTPS only, TLS 1.2 minimum, FTP disabled | Web app settings (steps 2–3) |
| No database password | System-assigned managed identity; `Authentication=ActiveDirectoryMsi` |
| Encrypted database connection | `Encrypt=yes`, `TrustServerCertificate=no`, built in code; server and database names validated so settings cannot add or weaken options |
| Microsoft Entra-only authentication | SQL server created with `--enable-ad-only-auth` |
| Least privilege | The app's database user has `SELECT` and `INSERT` on `dbo.registrations` only; schema changes are done by the administrator |
| Restricted database network access | Firewall rules for the app's outbound IPs only; *Allow Azure services* left off; temporary admin rule removed |
| Secret handling | `SECRET_KEY` generated and set without being printed; stored only as an App Service setting |
| No deployment credentials in CI | GitHub Actions has a read-only token and no Azure credentials |

## VM templates

| Control | In the template | Configured separately |
|---|---|---|
| No public IP; private NIC in an existing subnet | ✓ | |
| No inbound allow rules | (no NSG in the template) | NSG on the subnet |
| SSH public-key authentication only on Ubuntu | ✓ | |
| Windows password as a `securestring` without default | ✓ | |
| Approved images only (Windows Server 2019, Ubuntu 22.04 LTS) | ✓ for deployments from these templates | Azure Policy for all deployments |
| Trusted Launch and Guest Attestation | ✓ | |
| Who may deploy VMs or join the subnet | | Azure RBAC |

## Repository

| Control | Detail |
|---|---|
| Ignored files | `.env` and `.env.*` (except `.env.example`), keys and certificates, local databases, `build/`, `*.parameters.local.json`, office documents and PDFs |
| Placeholders | Documentation uses `<placeholders>` for subscription-specific names and IDs, and fictional data (`example.com` addresses) for tests |
| Deployment packages | `scripts/package_app.py` refuses to package tests, databases, `instance/`, `.env` files, keys, logs, backups and caches |
| Dependencies | Upper version bounds in every requirements file; `pip-audit --strict` locally and in CI (an unreachable advisory service fails the job) |
| CI | Official actions only, `contents: read` permission, checkout without persisted credentials |

## Known limitations

- No rate limiting on `POST /register`; it would be added at the platform or gateway level
- No HSTS header from the app (App Service's HTTPS-only redirect is used)
- No user accounts, admin interface or email delivery, by design
- No retention policy for registrations or App Service access logs (which contain client
  IP addresses, never form data)
- No monitoring or alerting (for example Application Insights)
- `SECRET_KEY` is a plain App Service setting; a Key Vault reference would be stronger
- Database access is restricted by IP firewall rules; a private endpoint would be stronger
- Two tabs of the same browser share one form token: after one is saved, the other leads
  to the first confirmation
- A session cookie copied within its 30-minute window still shows the confirmation (there
  is no authentication)
- The project has not had an independent security assessment
