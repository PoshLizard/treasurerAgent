---
version: 1
slug: "frontend-app-layout-tsx"
primary_target: "frontend/app/layout.tsx"
related_targets: ["frontend/app/globals.css","frontend/app/ui"]
---

# App shell (all routes)

Scope: the whole web app's visual world (sidebar shell, Process, Ask, Saved receipts, Receipt detail, Check requests, notices, toasts, loaders). Mode: Operate.

Job: the treasurer turns receipt photos into check requests, often on a phone at night, sometimes at a laptop. Money totals and review state are what they read first.

Constraints: keep the current layout, navigation, copy and behavior exactly. Always dark (no light theme). Sharp corners stay (no border radius anywhere). Phone-first.

## Direction contract

THESIS: The app reads like a trading app's watchlist and order ticket: money figures lead every row and card, and state is market color (green passed or approved, amber needs review, red failed or denied). It refuses the generic dark dashboard: navy cards, purple accent, glow, rounded tiles.

OWN-WORLD: Near-black cool-neutral ground, one-step-lighter panels, 1px hairlines, no shadows except the toast's soft drop, no radius. Geist for text, Geist Mono tabular figures for every amount. Trading green is the one action color (primary buttons, live activity, scan line); red is destructive and failed; amber is review. Status tags are flat tinted chips like price-change tags.

STORY: The treasurer sees totals and what needs attention at a glance, fixes flagged values, and sends a check request knowing exactly the amount.

FIRST VIEWPORT: Unchanged: sidebar (desktop 240px, phone top bar with 4-up nav), page title and muted description over a hairline, then the page's primary panel (upload drop zone on Process) in a centered column.

FORM: pinned. Signature move: saved receipts and requests are a watchlist (name and date left; mono total right with its status chip beneath in the change-chip slot); the check request footer is an order ticket (large mono total beside a green Request check button). seed: none (pinned) "change the look of the app overall to be a darker theme, with the nice and minimalist layout that it has currently almost like a crypto/stock trading app theme"

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
