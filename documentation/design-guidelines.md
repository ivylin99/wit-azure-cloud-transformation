# Design Guidelines

The shared visual design system for the WIT Informational Website (Phase 2) and the
Student Registration app (Phase 3).

> **Status:** tokens and the informational website's components are implemented
> (Phase 2). The registration app already loads the shared tokens. Its form and
> status-message components are specified below and are built in Phase 3.

## Principles

1. **Professional college portal**, not a classroom exercise: calm, credible, clear
2. **Clarity first**: one primary action per view and an obvious heading hierarchy
3. **Accessible by default**: WCAG 2.2 AA contrast, keyboard navigation, visible focus
4. **Consistent**: the same tokens, spacing, radii and buttons everywhere
5. **Restraint**: two subtle radial highlights (hero, CTA) and short hover transitions only.
   No decorative animation; `prefers-reduced-motion` is respected.
6. **Honest content**: WIT is fictional. Nothing official is invented, and illustrative
   content is labelled.

## Design tokens

**Concept:** *design tokens* are named values (colours, sizes, spacing) stored as CSS
custom properties, for example `--color-navy-900`. Components use the tokens, not
raw values, so a change in one place updates the whole design.

| Item | Location |
|---|---|
| Source of truth | `design-system/tokens.css` (tokens) and `design-system/components.css` (shared base, layout, buttons, cards, badges, header shell, footer) |
| Deployed copies | `information-app/static/css/` and `registration-app/static/css/` (`tokens.css`, `components.css`) |
| Load order | `tokens.css` → `components.css` → the app's own `style.css` |
| Sync / verify | `python scripts/sync_design_tokens.py` / `python scripts/sync_design_tokens.py --check` |

Each app ships its own copy because each is deployed on its own to App Service: neither
app reads files from the other at runtime. The sync script keeps the copies
byte-identical, and the `--check` mode is suitable for CI.

Components should use the **semantic aliases** (`--color-text`, `--color-primary`,
`--color-link`, `--color-surface` and so on) rather than palette values, wherever one exists.

### Colour (contrast measured against WCAG 2.2)

| Token | Value | Use | Contrast |
|---|---|---|---|
| `--color-navy-900` | `#0b1f3a` | Brand: header, hero, headings | white text 16.5:1 |
| `--color-navy-950` | `#07162b` | Footer, demo banner | n/a |
| `--color-navy-200` | `#c5d3e8` | Body text on navy | 10.9:1 on navy-900 |
| `--color-navy-300` | `#9fb3cf` | Secondary text on navy | 7.7:1 on navy-900 |
| `--color-teal-300` | `#5fd4c4` | Accents and CTA buttons on navy | 9.2:1 (navy text on teal) |
| `--color-teal-700` | `#0b7373` | Links, eyebrows, focus ring on light backgrounds | 5.7:1 on white |
| `--color-blue-600` | `#2563eb` | Primary button on light backgrounds | white text 5.2:1 |
| `--color-gray-900` | `#16202e` | Body text | 16.4:1 on white |
| `--color-gray-600` | `#566375` | Muted text | 6.1:1 white, 5.7:1 gray-50 |
| `--color-gray-50` | `#f6f8fb` | Alternate section background | n/a |
| `--color-gray-200` | `#dde4ee` | Borders | n/a |
| Status | success `#15803d`, error `#b91c1c`, warning `#b45309` | Messages and badges | text on matching tint ≥ 4.5:1 |

The Phase 1 teal (`#0f8a8a`) measured 4.18:1 on white, below the 4.5:1 AA minimum for
text, so links now use `--color-teal-700`.

### Typography

- System font stack (Inter if installed locally). There are no web-font downloads, so no
  third-party requests and no licensing questions.
- Scale: `--text-xs` 0.8125rem to `--text-xl` 1.375rem, then fluid `--text-2xl` (section titles)
  and `--text-display` (hero). Both use `clamp()`, so they grow smoothly between mobile and desktop.
- Line height 1.6 for body and 1.15 for headings; body copy is limited to about 56–68ch.

### Spacing, shape, depth and layout

- 4 px spacing scale (`--space-1` to `--space-20`), plus the fluid `--space-section` for section padding
- Radii: `--radius-sm` 6 px (buttons), `--radius-md` 10 px (cards), `--radius-lg` 16 px (panels), `--radius-pill`
- Shadows: `--shadow-sm` (resting card), `--shadow-md` (hover), `--shadow-lg` (panels, open menu)
- Content width 1200 px, with a fluid `--gutter` of 20–32 px

### Breakpoints (mobile-first, `min-width`)

| Name | Width | Main changes |
|---|---|---|
| base | < 640 px | Single column; full-width hero buttons; toggle menu |
| sm | 640 px | Schools in 2 columns |
| md | 768 px | Campuses in 3 columns; footer in 3 columns |
| lg | 1024 px | Full navigation bar; two-column hero and About section |
| xl | 1280 px | Schools in 4 columns |

CSS custom properties cannot be used inside `@media` queries, so the `--bp-*` tokens are
documentation; the media queries repeat these literal values.

## Components (informational website)

| Component | Classes | Notes |
|---|---|---|
| Brand / logo | `.brand`, `.logo-mark` | Original "W" monogram (inline SVG); also the favicon |
| Demo banner | `.demo-banner` | States that the site is a fictional demonstration |
| Navigation | `.site-header`, `.nav__list`, `.nav__link`, `.nav__link--cta`, `.nav-toggle` | Sticky; collapses below 1024 px; `aria-expanded`, Escape to close |
| Buttons | `.btn` with `--primary`, `--secondary`, `--on-dark`, `--ghost-on-dark`, and `--lg` | Minimum 44 px tall; optional trailing icon |
| Section header | Jinja macro `section_header()` with `.eyebrow`, `.section-title`, `.lead` | Same structure in every section |
| Card | `.card`, `.card__icon`, `.card__title`, `.card__text` | Campus and school cards |
| Tag / badge / chip | `.tag`, `.badge`, `.chip` | Campus role, "Demo content" label, example areas |
| Feature item | `.feature` | About section highlights |
| CTA panel | `.cta-panel` | Navy panel holding the registration link |
| Footer | `.site-footer` | Brand, link columns, legal disclaimer |
| Icons | Jinja macro `icon(name)` | Original 24 × 24 stroke icons; decorative (`aria-hidden`) |

Jinja macros live in `information-app/templates/macros/ui.html`.

## Components (registration website, Phase 3)

| Component | Specification |
|---|---|
| Header | Shared navy header shell with the app title ("Student Registration", shown from 768 px) and a "Back to the WIT website" link |
| Step list | Four numbered steps in the page intro, matching the four form sections |
| Form field | Jinja macros `text_field()` and `select_field()`: label above, help text, 1 px border, teal focus ring, input text at least 16 px (no zoom on iOS); error text in `--color-error` with an icon, linked with `aria-describedby`, and `aria-invalid` on the input |
| Error summary | Top of the form, `role="alert"`, focused after a failed submit, links to each invalid field; title counts the problems |
| Select | Native `<select>` with a custom arrow; programs grouped by school in `<optgroup>`s |
| Review | Live summary of the entered values before submitting (JavaScript); a short text fallback without JavaScript |
| Alert | Info and error banners using the status tokens |
| Confirmation | Card with a success accent, a highlighted registration reference and a summary list |

Jinja macros live in `registration-app/templates/macros/ui.html`.

## Accessibility checklist

- One `h1`, then sections (`h2`) and cards (`h3`), with no skipped levels (tested automatically)
- Skip link to `#main`; landmarks: banner, primary nav, main, footer navs
- Visible focus ring: teal-700 on light backgrounds, teal-300 on navy
- The mobile menu is usable without JavaScript: the list simply stays visible
- The hero diagram is an inline SVG with `role="img"`, `<title>` and `<desc>`; icons are `aria-hidden`
- Colour is never the only signal: "Main campus" and "Demo content" are written in text

## Content rules

- Do not invent official statistics, tuition fees, contact details, addresses, history,
  accreditation or rankings
- Facts used come from the project scenario: three campuses (Calgary main, Edmonton and
  Lethbridge branches), four schools, four departments, and the goal of online registration
- Example program areas carry a visible "Demo content" badge and a section note
- Use synthetic data (for example `student.demo01@example.com`) in screenshots

## Assets and usage rights

| Asset | Source | Rights |
|---|---|---|
| Logo mark, favicon, icons, campus diagram | Original, drawn for this project as inline SVG | Project's own |
| Fonts | User's system fonts; none bundled | n/a |
| Photographs | None used | n/a |

No institutional logos, stock photographs or third-party assets are used.
