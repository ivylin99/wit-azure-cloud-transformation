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
| ORM-based, parameterized database access (SQLAlchemy) | In place (model); queries Planned |
| Server-side input validation with allow-listed campus/school/program values | Planned |
| CSRF protection on the registration form | Planned |
| Generic error pages (no stack traces to users) | Planned |
| No passwords or sensitive personal data stored | In place (schema design) |
| Security headers (CSP, X-Content-Type-Options, frame options) | Planned |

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
