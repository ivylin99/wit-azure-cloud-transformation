# Architecture

> **Status:** proposed design. Nothing in this document has been deployed yet.

## Context

The Western Institute of Technology (WIT) is a fictional polytechnic college with a
Calgary data centre and branch sites in Edmonton and Lethbridge. A four-person group
project designs a hybrid Azure environment for it. This repository covers one
workstream of that project: **websites, Azure SQL and the instructor VM templates.**

## Workstream components

```
                    Internet (HTTPS only)
                           │
          ┌────────────────┴────────────────┐
          │  App Service Plan: asp-wit-web   │  (Linux, Canada Central)
          │  ┌──────────────────────────┐    │
          │  │ app-wit-information-ll26 │────┼──► link to registration app
          │  └──────────────────────────┘    │
          │  ┌──────────────────────────┐    │   system-assigned
          │  │ app-wit-registration-ll26│────┼──► managed identity
          │  └──────────────────────────┘    │          │
          └──────────────────────────────────┘          ▼
                                          ┌─────────────────────────────┐
                                          │ sql-wit-registration-ll26   │
                                          │  └─ sqldb-wit-registration  │
                                          │ Entra auth, restricted access│
                                          └─────────────────────────────┘

  rg-wit-instructor
    template-wit-win2019 ──► vm-wit-win2019   (Windows Server 2019)
    template-wit-ubuntu  ──► vm-wit-ubuntu    (Ubuntu Server 22.04 LTS)
    Azure Policy: allowed images only
    sg-wit-it-instructors: scoped deployment rights
```

## Design decisions

| Decision | Rationale |
|---|---|
| Two independent Flask apps on one App Service Plan | Matches the group design (Figure 6); one plan keeps cost low while each app deploys separately |
| SQLite locally, Azure SQL in the cloud | Fast local development at no cost; same SQLAlchemy models in both |
| Managed identity for SQL | No database password stored in code or app settings |
| Microsoft-derived ARM templates and Template Specs | Repeatable, versioned instructor self-service deployments |
| Azure Policy for allowed images | Enforces the two approved operating systems for instructors |

## Out of scope for this repository

Identity tenant design, networking/VPN, file shares, video notifications, grading
application, AKS, backup vaults and group-wide monitoring are owned by other
workstreams of the group project.
