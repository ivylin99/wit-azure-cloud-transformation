# Testing Checklist

Status values: **Pending** · **Pass** · **Fail** · **Blocked**.
Record date, tester role, expected and actual result, evidence file and limitations.

## Local (automated, Pytest)

Run each app's tests separately: both apps have a module named `app`.

| ID | Test | Expected result | Status |
|---|---|---|---|
| L-01 | Information app: `/` returns 200 (HTML) | 200 OK | Pass (Phase 2) |
| L-02 | Registration app starts and `/` returns 200 | 200 OK | Pass (Phase 1, re-run Phase 2) |
| L-03 | Registration config switching (development/testing/production) | Correct config class; unknown value rejected | Pass (Phase 1, re-run Phase 2) |
| L-04 | Valid registration stored | Record persisted; reference generated | Pending (Phase 3) |
| L-05 | Invalid registration input rejected | Form re-displayed with errors; nothing stored | Pending (Phase 3) |
| L-06 | Confirmation page shows reference | Reference displayed | Pending (Phase 3) |
| L-07 | Internal errors hidden from users | Generic error page; no stack trace | Pending (Phase 3) |
| L-08 | Ruff lint and format checks | No errors | Pass (local, Phase 2); CI pending |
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
| L-21 | Design token copies match `design-system/tokens.css` (`scripts/sync_design_tokens.py --check`) | In sync | Pass (Phase 2) |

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
