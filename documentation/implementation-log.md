# Implementation Log

Personal record of work on this workstream. (The official group team log is kept
separately in the shared team document.)

| Date | Duration | Phase | Work completed |
|---|---|---|---|
| 2026-12-03 | — | 1 | Created the independent repository, project structure, local Python environment, skeleton apps, design system draft and initial documentation. No Azure resources created. |
| 2026-12-03 | — | 2 | Built the informational website on branch `feature/phase-2-information-website`: shared design tokens (`design-system/tokens.css` plus sync script), reusable Jinja macros and partials, single-page site (hero, About, Campuses, Schools, Registration CTA, footer), mobile navigation, security headers and validated registration URL. Expanded tests from 2 to 24. Checked layout at 1440/1280/768/390 px in Chrome. Moved the local port to 5050 (macOS AirPlay uses 5000). No Azure resources created. |
| 2026-12-03 | — | 2 | Phase 2 reviewed, committed and merged into `develop` (PR #1). |
| 2026-12-03 | — | 3 | Built the registration website on branch `feature/phase-3-registration-website`: four-step form (personal information, campus, school and program, review), school-filtered program list, client-side and server-side validation, CSRF protection, SQLite persistence in a transaction with a unique reference and retry, Post/Redirect/Get confirmation, generic error pages, security headers. Extracted shared components into `design-system/components.css` and generalized the sync script (information site visually unchanged: 0 computed-style differences). Registration tests grew from 4 to 101. Checked both sites in Chrome at 1440/1280/768/390 px and without JavaScript. No Azure resources created. |
| 2026-12-03 | — | 3 | Full repository review before merging Phase 3 (findings below). Fixed four issues with regression tests (registration tests 101 → 111), rewrote the README, aligned all documentation with the 11-phase roadmap, and re-verified the full workflow in Chrome, with `curl` and with read-only SQLite queries. No Azure resources created. |

## Phase 3 review findings (2026-12-03)

Severity: **Critical** (exploitable or data loss now), **High** (breaks deployment or a
core promise), **Medium** (security or correctness risk under realistic misconfiguration),
**Low** (minor, documentation or hardening).

| # | Severity | Finding | Resolution |
|---|---|---|---|
| 1 | High | Production ran `CREATE TABLE` at startup. On Azure SQL the app identity will have data permissions only, so startup could fail, and schema changes should not happen implicitly | Fixed: `AUTO_CREATE_TABLES` is off in production; schema applied by script. Regression test |
| 2 | Medium | Development used a fixed fallback `SECRET_KEY` from the code. If deployed without `APP_ENV=production`, anyone could forge session cookies | Fixed: random key per process when unset; production also requires 32+ characters. Regression tests |
| 3 | Medium | Text columns used `String`, which compiles to `VARCHAR` on SQL Server and cannot hold every Unicode name | Fixed: `Unicode` columns (`NVARCHAR`); DDL and schema-script consistency tests |
| 4 | Medium | README told users to `cp .env.example .env`, but nothing loads `.env`; the example also contained a placeholder secret | Fixed: documented `set -a; source .env; set +a`; secret commented out |
| 5 | Low | The environment-variable test patched the config class instead of reading the environment | Fixed: the test reloads the config module with the variable set |
| 6 | Low | Outdated text: model docstring, "DRAFT (Phase 1)" schema headers, `scripts/README.md` said "planned" although the sync script exists, phase numbers in comments | Fixed |
| 7 | Low | Resubmitting the form (Back and submit, or without JavaScript) creates a second record with a new reference | Documented; no duplicate detection by design |
| 8 | Low | No rate limiting and no HSTS header | Documented as outstanding production items (platform level, Phases 8–9) |
| 9 | Low | Confirmation stays viewable in the submitting browser session until it closes (shared computers) | Documented |
| 10 | Low | CSP and URL validation code exists in both apps | Accepted: the apps are deployed independently and share no runtime code |

No Critical findings. Dependency check: no known vulnerabilities (OSV query); `pip-audit`
not installed. Not tested: Safari, Firefox, real devices, screen readers, real 200 % zoom,
axe/Lighthouse.
