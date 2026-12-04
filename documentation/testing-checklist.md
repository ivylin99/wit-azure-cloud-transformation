# Testing Checklist

Status values: **Pending** · **Pass** · **Fail** · **Blocked**.
Record date, tester role, expected and actual result, evidence file and limitations.

## Local (automated, Pytest)

Run each app's tests separately: both apps have a module named `app`.

| ID | Test | Expected result | Status |
|---|---|---|---|
| L-01 | Information app: `/` returns 200 (HTML) | 200 OK | Pass (Phase 2) |
| L-02 | Registration app starts and `/` returns 200 | 200 OK | Pass (Phase 3) |
| L-03 | Registration config switching (development/testing/production) | Correct config class; unknown value rejected; production requires `SECRET_KEY` and `DATABASE_URL` | Pass (Phase 3) |
| L-04 | Valid registration stored | One row persisted; unique reference generated | Pass (Phase 3) |
| L-05 | Invalid registration input rejected (missing, too long, bad email, unknown codes, school/program mismatch, unconfirmed) | 400; form re-shown with errors and values; nothing stored | Pass (Phase 3) |
| L-06 | Confirmation page shows reference | Reference and summary shown after a 303 redirect | Pass (Phase 3) |
| L-07 | Internal errors hidden from users | Generic 503 message; no stack trace; nothing stored; no form data in logs | Pass (Phase 3) |
| L-08 | Ruff lint and format checks | No errors | Pass (local, Phase 2; GitHub Actions, Phase 4) |
| L-09 | Information app: `/health` | `{"status": "ok"}` | Pass (Phase 2) |
| L-10 | Calgary, Edmonton, Lethbridge rendered with correct main/branch roles | All present | Pass (Phase 2) |
| L-11 | Four schools rendered, each with its card | All present | Pass (Phase 2) |
| L-12 | Illustrative program areas labelled "Demo content"; fictional-institution disclaimer present | Labels and disclaimer present | Pass (Phase 2) |
| L-13 | Primary navigation: Home, About, Campuses, Schools, Registration, in order | Correct anchors and labels | Pass (Phase 2) |
| L-14 | Every in-page link has a matching target id | No broken anchors | Pass (Phase 2) |
| L-15 | Registration links use the configured URL (config override and environment variable) | 3 links use the URL | Pass (Phase 2) |
| L-16 | Invalid registration URL (`javascript:`, relative, `ftp:`, empty) rejected at startup | `ValueError` | Pass (Phase 2) |
| L-17 | Security headers (CSP, nosniff, frame denial, referrer policy) | Present on responses | Pass (Phase 2) |
| L-18 | One `h1`, no skipped heading levels | Valid outline | Pass (Phase 2) |
| L-19 | Mobile toggle has `aria-controls`/`aria-expanded`; skip link targets `main` | Present | Pass (Phase 2) |
| L-20 | Static assets served (tokens.css, style.css, main.js) | 200 OK | Pass (Phase 2) |
| L-21 | Design system copies match `design-system/` (`scripts/sync_design_tokens.py --check`) | In sync | Pass (Phase 3: tokens.css and components.css) |
| L-22 | CSRF: POST without a token, with a wrong token or without a session | 400; nothing stored | Pass (Phase 3) |
| L-23 | Refresh after submit | Confirmation shown again; still one row (PRG) | Pass (Phase 3) |
| L-24 | Confirmation without a session reference, or from another browser session | Redirect to the form; no data shown | Pass (Phase 3) |
| L-25 | Duplicate reference generated | Retried with a new reference; after 5 collisions a generic error | Pass (Phase 3) |
| L-26 | HTML and SQL-like text in names | Escaped on output; rejected by the name rules; stored safely via the ORM | Pass (Phase 3) |
| L-27 | Oversized request body | 413 error page | Pass (Phase 3) |
| L-28 | Registration app security headers and `Cache-Control: no-store` on HTML; cookie `HttpOnly`, `SameSite=Lax` (and `Secure` in production) | Present | Pass (Phase 3) |
| L-29 | `INFORMATION_APP_URL` default, config and environment override; invalid values rejected | Links use the URL; `ValueError` for invalid | Pass (Phase 3) |
| L-30 | Tests never use the development database | Each test uses a temporary SQLite file | Pass (Phase 3) |
| L-31 | Environment variable read for `INFORMATION_APP_URL` (config module reloaded, not patched) | Links use the URL | Pass (Phase 3 review) |
| L-32 | Development without `SECRET_KEY` uses a random key, never a key from the code | Different random key per start | Pass (Phase 3 review) |
| L-33 | Production rejects a `SECRET_KEY` shorter than 32 characters | `RuntimeError` | Pass (Phase 3 review) |
| L-34 | Production does not create tables; development does | No tables / `registrations` created | Pass (Phase 3 review) |
| L-35 | Model compiles to `NVARCHAR` and `DATETIMEOFFSET` for SQL Server; schema scripts match the model | Matching DDL | Pass (Phase 3 review; DDL only, no live Azure SQL) |
| L-36 | Unicode names round-trip through SQLite; `created_at` is the current UTC time | Values unchanged | Pass (Phase 3 review) |
| L-37 | Each app's tests pass when the app folder is copied on its own (independent deployment) | 24 and 109 passed (2 schema-file tests need the repo) | Pass (Phase 3 review, manual) |

| L-38 | `FLASK_DEBUG=1` does not enable debug mode (both apps) | `app.debug` is False | Pass (Phase 4) |

## Repository tests (Phase 4): `pytest tests/tools tests/integration`

| ID | Test | Expected result | Status |
|---|---|---|---|
| I-01 | Both apps start under gunicorn from their deployment packages; `/health` 200 JSON | Healthy | Pass |
| I-02 | Informational homepage links to the configured registration URL | All links match | Pass |
| I-03 | CSS and JavaScript served with correct content types (both apps) | 200, `text/css`, `javascript` | Pass |
| I-04 | Full workflow under gunicorn (production config, 2 workers): form → CSRF → submit → 303 → confirmation → reference in SQLite → 3 refreshes add nothing → return link → other session redirected → no personal data in logs | All steps pass | Pass |
| I-05 | Server-side validation over HTTP without a browser | 400, messages, nothing stored | Pass |
| I-06 | Generic 404 and CSRF error pages; no tracebacks or debugger | Generic pages | Pass |
| I-07 | Production refuses missing/short `SECRET_KEY`, missing `DATABASE_URL`, unsafe `INFORMATION_APP_URL`; no SQLite fallback | Non-zero exit, message in log, no `instance/` | Pass |
| I-08 | Informational app refuses an unsafe `REGISTRATION_APP_URL` | Non-zero exit | Pass |
| I-09 | Production does not create tables; saving then fails with a generic 503 and logs only the error type | No tables; generic message | Pass |
| I-10 | `FLASK_DEBUG=1` ignored under gunicorn | No debugger page | Pass |
| I-11 | Graceful shutdown on SIGTERM (both apps, 2 workers) | Exit code 0 | Pass |
| T-01 | `package_app.py`: packages contain runtime files only; forbidden and stale files detected; zip has app files at its root | As expected | Pass |
| T-02 | `inspect_sqlite.py`: read-only, no personal data, no file creation, newest references first, argument limits | As expected | Pass |
| P-01 | Each package runs with only its own `requirements.txt` installed (fresh virtual environments) | `/health` 200; no dev tools installed | Pass (manual) |
| P-02 | Every CI job's install and commands replayed in fresh Python 3.13 environments | All pass | Pass (manual); also passed on GitHub Actions (run 47264547741) |
| S-01 | `pip-audit --strict` on all three requirements files | No known vulnerabilities | Pass |
| S-02 | pip-audit with the vulnerability service unreachable | Exit code 1 (not a pass) | Pass |

| I-12 | Same form sent again under gunicorn → original confirmation with notice, no new record | 303, notice, count unchanged | Pass |
| I-13 | 4 identical copies of one form sent simultaneously (2 workers) | No server errors; each request 303/409; 1–4 records. Observed: 4 records (documented limitation) | Pass |
| L-39 | One-time submission token: resubmission → original confirmation; repeated resubmissions; correct-and-resubmit after 400; retry after a database failure (503); missing/forged/malformed token → 409; new form allows a new registration; token from another browser is stale | As expected, no duplicates | Pass (Phase 4) |
| L-40 | Confirmation lifetime: available at 30:00, expired at 30:01, session cleared, future save time rejected, lifetime configurable, resubmission after expiry saves nothing | As expected | Pass (Phase 4) |
| L-41 | Non-ASCII CSRF or submission token | 400 / 409, not 500 | Pass (Phase 4 fix) |

Latest run (2026-12-03): information app 25 passed, registration app 133 passed, repository
tests 33 passed (17 integration, 16 tooling), Ruff lint and format clean, design-system
files in sync, pip-audit clean. The new messages were also checked visually in Chrome.
The development database was unchanged by all test runs (SHA-256 compared before and after).

## Browser checks: informational website (Phase 2, 2026-12-03)

Method: local server in Chrome via browser automation. Exact widths were rendered in
same-origin `srcdoc` iframes, because the browser window could not reach 1440 px on the
test machine's screen. Measurements were scripted (**automated**); the visual review of
screenshots was **manual**.

| Check | 1440 | 1280 | 768 | 390 | Type |
|---|---|---|---|---|---|
| No horizontal overflow | Pass | Pass | Pass | Pass | Automated |
| Navigation: full bar (≥1024) or toggle menu | Bar | Bar | Toggle | Toggle | Automated |
| Toggle opens, label changes, Escape closes and returns focus | n/a | n/a | Pass | Pass | Automated |
| Grid columns (hero / campuses / schools) | 2 / 3 / 4 | 2 / 3 / 4 | 1 / 3 / 2 | 1 / 1 / 1 | Automated |
| Touch targets ≥ 44 px (buttons, toggle) | Pass | Pass | Pass | Pass | Automated |
| No positive `tabindex`; DOM tab order logical | Pass | Pass | Pass | Pass | Automated |
| No `<img>` without alt; SVG diagram labelled | Pass | Pass | Pass | Pass | Automated |
| No console errors | Pass | n/a | n/a | n/a | Automated |
| Visible focus ring on light and navy backgrounds | Pass | n/a | n/a | Pass | Manual |
| Typography readable, spacing consistent, cards aligned | Pass | Pass | Pass | Pass | Manual (screenshots) |
| Colour contrast ≥ 4.5:1 for text | Pass | Pass | Pass | Pass | Computed from tokens (see design guidelines) |

Not yet tested: real mobile devices, Safari and Firefox, screen readers (VoiceOver/NVDA),
200 % browser zoom, and automated accessibility audit tools (for example axe or Lighthouse,
which were not installed).

After extracting the shared `components.css` in Phase 3, the information site was
re-checked: computed styles of all 268 elements matched the Phase 2 baseline at 1440 and
390 px (0 differences).

## Browser checks: registration website (Phase 3, 2026-12-03)

Same method as above (Chrome, local server, `srcdoc` iframes for exact widths).
Screenshots: `evidence/raw/phase-3/` (local only, git-ignored).

| Check | 1440 | 1280 | 768 | 390 | Type |
|---|---|---|---|---|---|
| No horizontal overflow (form, error state, confirmation) | Pass | Pass | Pass | Pass | Automated |
| Layout: form + side cards in 2 columns (≥1024) or stacked | 2 | 2 | 1 | 1 | Automated |
| Touch targets ≥ 44 px; input text ≥ 16 px | Pass | Pass | Pass | Pass | Automated |
| No console errors | Pass | n/a | n/a | n/a | Automated |
| Visual review of form, errors, review and confirmation | Pass | Pass | Pass | Pass | Manual (screenshots) |

| Workflow check | Result | Type |
|---|---|---|
| Empty submit: 7 inline errors, error summary focused, `aria-invalid` set | Pass | Automated |
| Email error shown on leaving the field | Pass | Automated |
| Choosing a school filters the programs; changing school clears an incompatible program and says why | Pass | Automated |
| Review summary updates as fields change | Pass | Automated |
| Valid submit (Unicode name) → confirmation with reference; refresh keeps one row | Pass | Automated + SQLite query |
| Server error state keeps entered values, including a school/program mismatch | Pass | Automated |
| Without JavaScript: all programs grouped by school, review fallback text, native validation | Pass | Automated |
| Tab order logical; one `h1`; no positive `tabindex` | Pass | Automated |
| Links between the two sites in both directions | Pass | Automated |
| Server log contains no form contents | Pass | Manual |

### Phase 3 review re-run (2026-12-03)

| Check | Result | Type |
|---|---|---|
| Informational site → "Register as a student" → registration form | Pass | Automated (real click) |
| Typing with the keyboard; email error on leaving the field; error clears when fixed | Pass | Automated (real keystrokes) |
| Business programs listed for School of Business; switching to School of IT clears Accounting with a message | Pass | Automated |
| Submit without confirmation: summary with 1 problem, focus moves to summary; summary link focuses the checkbox | Pass | Automated |
| Valid submit → `/confirmation` with reference; reload shows the same reference; one new row in SQLite | Pass | Automated + read-only SQLite query |
| "Back to the WIT website" returns to the informational site | Pass | Automated |
| Server-side validation without the browser (`curl`): missing CSRF 400, bad email and school/program mismatch 400 | Pass | Automated |
| Configurable URLs on running servers (`INFORMATION_APP_URL`, `REGISTRATION_APP_URL` set to test hostnames); `javascript:` URL refused at startup | Pass | Automated |
| No horizontal overflow at 320 px (WCAG reflow width) and 640/720 px (equivalent to 200 % zoom on 1280/1440 px windows) on the form and confirmation | Pass | Automated (simulated with viewport width; real browser zoom not tested) |
| No console errors | Pass | Automated |
| Server log contains no names or email addresses | Pass | Automated (log search) |

Not available on the test machine: Firefox (not installed) and Safari automation (needs
`safaridriver --enable`, a system setting that was not changed).

## Azure (manual, with evidence)

| ID | Test | Expected result | Status |
|---|---|---|---|
| A-01 | Informational site reachable over HTTPS | Page loads; HTTP redirects to HTTPS | Pending |
| A-01b | Informational site's registration links point to the Azure registration app | `REGISTRATION_APP_URL` app setting applied | Pending |
| A-02 | Registration submitted from Azure web app | Success page with reference | Pending |
| A-03 | Record queried in Azure SQL | Row present with matching reference | Pending |
| A-04 | Web app connects through managed identity | No SQL password in app settings | Pending |
| A-05 | SQL not publicly open | Connection from unapproved client denied | Pending |
| A-06 | `it.instructor01` deploys Windows Server 2019 from template | Deployment succeeds | Pending |
| A-07 | `it.instructor01` deploys Ubuntu 22.04 LTS from template | Deployment succeeds | Pending |
| A-08 | Unapproved image deployment | Denied by Azure Policy | Pending |
| A-09 | `business.instructor01` attempts deployment | Denied (no RBAC permission) | Pending |
| A-10 | Required tags present on all resources | Project/Department/Environment/CostCenter set | Pending |
| A-11 | SQL point-in-time restore (representative) | Database restored to new name | Pending |
