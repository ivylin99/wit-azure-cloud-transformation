# Testing Checklist

Status values: **Pending** · **Pass** · **Fail** · **Blocked**.
Record date, tester role, expected and actual result, evidence file and limitations.

## Local (automated, Pytest)

| ID | Test | Expected result | Status |
|---|---|---|---|
| L-01 | Information app starts and `/` returns 200 | 200 OK | Pass (smoke test, Phase 1) |
| L-02 | Registration app starts and `/` returns 200 | 200 OK | Pass (smoke test, Phase 1) |
| L-03 | Configuration switching (development/testing/production) | Correct config class; unknown value rejected | Pass (Phase 1) |
| L-04 | Valid registration stored | Record persisted; reference generated | Pending |
| L-05 | Invalid input rejected (missing fields, bad email, unknown campus/school/program) | Form re-displayed with errors; nothing stored | Pending |
| L-06 | Confirmation page shows reference | Reference displayed | Pending |
| L-07 | Internal errors hidden from users | Generic error page; no stack trace | Pending |
| L-08 | Ruff lint and format checks | No errors | Pending (CI) |

## Azure (manual, with evidence)

| ID | Test | Expected result | Status |
|---|---|---|---|
| A-01 | Informational site reachable over HTTPS | Page loads; HTTP redirects to HTTPS | Pending |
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
