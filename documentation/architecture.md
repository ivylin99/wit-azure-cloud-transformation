# Architecture

> **Status:** the informational website runs locally (Phase 2). All Azure components below
> are **proposed** and have not been deployed.

## Context

The Western Institute of Technology (WIT) is a fictional polytechnic college with a
Calgary data centre and branch sites in Edmonton and Lethbridge. A four-person group
project designs a hybrid Azure environment for it. This repository covers one
workstream of that project: **websites, Azure SQL and the instructor VM templates.**

## Workstream components (target)

```
                    Internet (HTTPS only)
                           │
          ┌────────────────┴────────────────┐
          │  App Service Plan: asp-wit-web   │  (Linux, Canada Central)
          │  ┌──────────────────────────┐    │
          │  │ app-wit-information-ll26 │────┼──► link (REGISTRATION_APP_URL)
          │  └──────────────────────────┘    │          │
          │  ┌──────────────────────────┐ ◄──┼──────────┘
          │  │ app-wit-registration-ll26│────┼──► system-assigned
          │  └──────────────────────────┘    │    managed identity
          └──────────────────────────────────┘          │
                                                        ▼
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

The two apps are linked only by a URL: the informational site links to the registration
app's address, read from the `REGISTRATION_APP_URL` setting. They share no code, files or
database, so each deploys and scales independently.

## Informational website structure (implemented)

```
information-app/
├── app.py            Application factory, routes (/ and /health), security headers,
│                     registration URL validation
├── content.py        Site content (navigation, campuses, schools) as frozen dataclasses
├── templates/
│   ├── base.html     Page shell: head, demo banner, header, main, footer
│   ├── index.html    Single page that includes each section in order
│   ├── macros/ui.html        Reusable macros: icon, logo, brand, button, section_header
│   ├── partials/header.html  Sticky header and primary navigation
│   ├── partials/footer.html  Footer navigation and disclaimer
│   └── sections/             hero, about, campuses, schools, register
├── static/
│   ├── css/tokens.css  Synced copy of design-system/tokens.css
│   ├── css/style.css   Base, layout and component styles (mobile-first)
│   ├── js/main.js      Mobile menu toggle and active-section highlighting
│   └── images/favicon.svg
└── tests/            Pytest suite (24 tests)
```

**Separation of concerns:** content lives in `content.py`, routing and configuration in
`app.py`, and presentation in the templates and static files. Updating campus or school
text needs no template change.

**Concepts introduced in Phase 2**

| Concept | How it is used |
|---|---|
| Application factory with `test_config` | `create_app({...})` lets tests override settings (for example the registration URL) without environment variables |
| Context processor | Injects shared values (navigation, institution name, registration URL) into every template |
| Jinja `include` and macros | `include` places a partial template; a macro is a reusable template function (for example `button()`), keeping markup consistent |
| Security headers via `after_request` | Every response gets a Content Security Policy (CSP), `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy` |
| Progressive enhancement | The page works without JavaScript; JavaScript only adds the collapsible menu and section highlighting |
| `IntersectionObserver` | A browser API that reports when a section crosses the middle of the viewport, used to set `aria-current` on the matching navigation link |
| CSS subgrid | School cards share their parent grid's row tracks, so titles, descriptions and dividers line up across cards |

## Design decisions

| Decision | Rationale |
|---|---|
| Two independent Flask apps on one App Service Plan | Matches the group design (Figure 6); one plan keeps cost low while each app deploys separately |
| Single-page informational site with section anchors | Meets the navigation requirement without extra routes or templates to maintain |
| Registration URL from configuration, validated | Works locally and on Azure with no code change; rejects `javascript:` and relative URLs |
| Strict CSP (`'self'` only, no inline scripts or styles) | Limits the impact of any injected markup; possible because all assets are local |
| Tokens copied per app, with a sync script | Shared design without a runtime dependency between deployment folders |
| SQLite locally, Azure SQL in the cloud | Fast local development at no cost; same SQLAlchemy models in both |
| Managed identity for SQL | No database password in code or app settings |
| Microsoft-derived ARM templates and Template Specs | Repeatable, versioned instructor self-service deployments |
| Azure Policy for allowed images | Enforces the two approved operating systems for instructors |

## Out of scope for this repository

Identity tenant design, networking/VPN, file shares, video notifications, the grading
application, AKS, backup vaults and group-wide monitoring are owned by other
workstreams of the group project.
