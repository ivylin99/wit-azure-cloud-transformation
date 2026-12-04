# Design Guidelines

Shared design system for the Informational Website and the Student Registration
app. Both apps carry an identical token block at the top of `static/css/style.css`
so each can be deployed independently while looking like one product.

> **Status:** tokens and base styles drafted (Phase 1). Components below are the
> target specification for Phase 2.

## Principles

1. **Professional college portal**, not a classroom exercise: calm, credible, clear
2. **Clarity first**: one primary action per view, obvious hierarchy
3. **Accessible by default**: WCAG 2.2 AA contrast, keyboard navigation, visible focus
4. **Consistent**: the same spacing, radii, buttons and messages everywhere
5. **Purposeful motion**: short transitions only; respect `prefers-reduced-motion`

## Colour

| Token | Value | Use |
|---|---|---|
| `--color-navy-900` | `#0b1f3a` | Primary brand: header, headings, footer |
| `--color-navy-700` | `#16335c` | Secondary surfaces, hover on dark |
| `--color-blue-600` | `#2563eb` | Primary buttons |
| `--color-teal-600` | `#0f8a8a` | Links, focus ring, accents |
| `--color-bg` | `#ffffff` | Page background |
| `--color-surface` | `#f5f7fa` | Section bands, cards on white |
| `--color-border` | `#d9e0ea` | Card and input borders |
| `--color-text` | `#1b2533` | Body text |
| `--color-text-muted` | `#5b6878` | Secondary text |
| `--color-success` / `--color-error` / `--color-warning` | `#15803d` / `#b91c1c` / `#b45309` | Status messages |

Never use colour alone to convey state; pair it with text or an icon.

## Typography

- Family: Inter where available, otherwise the system UI stack (no web-font download required)
- Scale: 0.875 / 1 / 1.25 / 1.75 / 2.5 rem
- Body line height 1.6; headings 1.2
- Line length for body copy: about 60–75 characters

## Spacing and layout

- 4 px base scale: `--space-1` (4 px) up to `--space-12` (48 px)
- Content container: max 1120 px, centred, 24 px side padding
- Mobile-first breakpoints: 640 px (tablet), 1024 px (desktop)
- Card grids: 1 column on mobile, 2 on tablet, 3–4 on desktop

## Components (Phase 2 specification)

| Component | Specification |
|---|---|
| Navigation bar | Navy background, brand left, links right; collapses to a toggle button below 640 px with `aria-expanded` |
| Hero | Full-width navy-to-navy-700 band, headline, one-line supporting text, primary call-to-action |
| Card | White, 1 px border, `--radius-md`, `--shadow-card`, 24 px padding; title, short text, optional link |
| Button | Primary (blue fill), secondary (navy outline); min 44 px tall; disabled and loading states |
| Form field | Label above input, help text below, 1 px border, teal focus ring; error text in red with `aria-describedby` |
| Status message | Success / error / info banners with icon and heading; `role="status"` or `role="alert"` |
| Footer | Navy, links grouped in columns, demonstration-content disclaimer |

## Content rules

- Do not invent official statistics, tuition fees, contact details or history
- Label placeholder information clearly as **demonstration content**
- Use synthetic names and emails (for example `student.demo01@example.com`) in screenshots

## Informational website: page map (Phase 2)

1. Navigation bar
2. Hero introducing WIT
3. About WIT
4. Campus cards: Calgary, Edmonton, Lethbridge
5. School cards: Information Technology, Business, Health, Hospitality
6. Student registration call-to-action (links to the registration app)
7. Footer

## Registration app: flow (Phase 2)

Form (first name, last name, email, campus, school, program) → client-side validation →
server-side validation → save → confirmation page with registration reference.
Errors are shown inline next to each field and summarized at the top of the form.
