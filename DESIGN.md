---
name: Treasurer Agent
description: A phone-first, always-dark ledger for one student organization treasurer, laid out like a trading app's watchlist and order ticket.
colors:
  ground: "#0b0d0f"
  rail: "#0f1215"
  surface: "#14171b"
  raise: "#1b1f24"
  ink: "#e7e9ec"
  muted: "#8d949d"
  line: "#23282e"
  line-strong: "#353b43"
  ok: "#2fc387"
  warn: "#e8b44c"
  error: "#f2565f"
typography:
  headline:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.33
    letterSpacing: "-0.025em"
  title:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 600
    lineHeight: 1.55
  body:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.43
  label:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.33
    letterSpacing: "0.05em"
  chip:
    fontFamily: "Geist, ui-sans-serif, system-ui, sans-serif"
    fontSize: "11px"
    fontWeight: 600
    letterSpacing: "0.05em"
  figure-hero:
    fontFamily: "Geist Mono, ui-monospace, monospace"
    fontSize: "1.5rem"
    fontWeight: 500
    letterSpacing: "-0.025em"
    fontFeature: "tnum"
  figure-row:
    fontFamily: "Geist Mono, ui-monospace, monospace"
    fontSize: "1.125rem"
    fontWeight: 500
    fontFeature: "tnum"
  figure:
    fontFamily: "Geist Mono, ui-monospace, monospace"
    fontSize: "0.875rem"
    fontWeight: 400
    fontFeature: "tnum"
rounded:
  none: "0px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "12px"
  lg: "16px"
  xl: "20px"
  2xl: "24px"
  3xl: "40px"
components:
  button-primary:
    backgroundColor: "{colors.ok}"
    textColor: "{colors.ground}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "8px 16px"
  button-primary-disabled:
    backgroundColor: "{colors.raise}"
    textColor: "{colors.muted}"
  button-secondary:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.none}"
    padding: "8px 16px"
  button-secondary-hover:
    backgroundColor: "{colors.raise}"
  button-destructive:
    backgroundColor: "{colors.error}"
    textColor: "{colors.ground}"
    rounded: "{rounded.none}"
    padding: "8px 16px"
  input:
    backgroundColor: "{colors.ground}"
    textColor: "{colors.ink}"
    typography: "{typography.body}"
    rounded: "{rounded.none}"
    padding: "6px 8px"
  panel:
    backgroundColor: "{colors.surface}"
    rounded: "{rounded.none}"
    padding: "16px"
  chip-ok:
    textColor: "{colors.ok}"
    typography: "{typography.chip}"
    padding: "2px 6px"
  chip-warn:
    textColor: "{colors.warn}"
    typography: "{typography.chip}"
    padding: "2px 6px"
  chip-error:
    textColor: "{colors.error}"
    typography: "{typography.chip}"
    padding: "2px 6px"
  nav-item:
    textColor: "{colors.muted}"
    padding: "8px"
  nav-item-active:
    backgroundColor: "{colors.raise}"
    textColor: "{colors.ink}"
---

# Design System: Treasurer Agent

## Overview

**Creative North Star: "The Watchlist and the Order Ticket"**

The app reads like a brokerage app pointed at a student organization's money. Every row and card leads with its figure, set in tabular mono on the right where a stock's price would sit, and state is colored the way a market colors prices: green for passed, ready or approved, amber for needs review, red for failed or denied. The check request ends in an order ticket: a large mono total that turns green once the request is ready, beside a green button that sends it.

The ground is a near-black, slightly cool neutral. Panels sit one tonal step above it and are drawn by 1px hairlines, not shadows. Corners are square everywhere, icons use square caps and mitered joins, and nothing glows. The density is a working tool's: compact rows, small body text, a muted secondary voice that still clears contrast on every surface. It is always dark; there is no light theme.

The confirmed rejection is the generic dark dashboard: navy cards, a purple accent, glows, rounded tiles.

**Key Characteristics:**
- Always dark, near-black cool-neutral ground with tonal panels one step lighter.
- Square corners on every element (0px radius), 1px hairlines for structure.
- Geist for words, Geist Mono with tabular figures for every amount.
- Green is the single action color and the "good" state; amber and red are reserved for review and failure.
- Phone-first: the sidebar collapses to a top bar with a 4-up nav, and every panel works at 390px.

## Colors

A monochrome cool-neutral ladder with three market-state colors, one of which doubles as the only action color.

### Primary
- **Trading Green** (`ok`): the one action color and the "good" state. Fills primary buttons, the active nav icon, the scan line and blinking squares of live activity, the ready check total, the logo's top face, the text caret, native control accents and (at 32%) text selection. Tinted at 15% behind "Approved" and "Ready" chips and at 10% behind the "All checks passed" band.

### Secondary
- **Review Amber** (`warn`): anything that needs the treasurer's eyes. "Needs review" chips, the flagged-issues band on a receipt (10% tint behind amber heading), "N flagged" counts in receipt rows.

### Tertiary
- **Loss Red** (`error`): failed, denied and destructive. Failed and denied chips, the Delete confirmation (10% tint, 60% border, solid red confirm button), the toast's border and square marker, inline request errors.

### Neutral
- **Ground** (`ground`): the page, and inputs recessed into a panel. Also the text color on solid green and red buttons.
- **Rail** (`rail`): the sidebar on desktop and top bar on phone, a half step above the ground.
- **Surface** (`surface`): panels, lists, cards, the toast.
- **Raise** (`raise`): row hover, the current nav item, and the disabled primary button.
- **Ink** (`ink`): primary text and the focus outline.
- **Muted** (`muted`): descriptions, dates, column headers, placeholders, inactive nav.
- **Hairline** (`line`): panel borders, row dividers, the rule under the page header.
- **Strong Hairline** (`line-strong`): input borders, secondary button borders, the current nav item's border, the drop zone's dashed border, scrollbar thumb.

### Named Rules
**The One Action Color Rule.** Green is the only color that means "do this". A new action gets the green primary button or the hairline secondary button, never a new hue.

**The Market Color Rule.** State uses exactly three colors with fixed meanings: green good, amber review, red bad. Never use amber or red decoratively, and never use green for a state that is not good.

**The Grey When Off Rule.** A disabled primary turns grey (raise fill, muted text, line border), not dimmed green, because a faded green still reads as live.

## Typography

**Body Font:** Geist (via next/font, with system sans fallback)
**Mono Font:** Geist Mono (with system monospace fallback)

**Character:** Geist carries every word in a plain, compact voice; Geist Mono with tabular figures carries every amount, so columns of money line up digit for digit like a quote board.

### Hierarchy
- **Headline** (600, 1.5rem, tight tracking): the page title in the page header. One per page.
- **Title** (600, 1.125rem): section headings ("Requested") and the merchant name on a receipt card, which is set uppercase with wide tracking like a ticker name.
- **Body** (400, 0.875rem): the default for forms, rows, descriptions and panels. Answers in Ask use relaxed leading. Row primary names step up to the 1rem base at medium weight.
- **Label** (600, 0.75rem, 0.05em tracking, uppercase): table column headers and the small section labels inside an answer ("Next steps", "Sources", "Thinking"). Form field labels in the receipt editor use 0.75rem muted, sentence case.
- **Chip** (600, 11px, 0.05em tracking, uppercase): status chips only.
- **Figure Hero** (Geist Mono 500, 1.5rem rising to 1.875rem at 640px on the receipt card, tight tracking, tabular): the receipt total and the check request total.
- **Figure Row** (Geist Mono 500, 1.125rem, tabular): the total on each saved receipt and check request row.
- **Figure** (Geist Mono 400, 0.875rem, tabular): line items, subtotal, tax, tip, totals in the picker, and the balance input. Item codes and quantity math use mono at 0.75rem muted.

### Named Rules
**The Every Amount Is Mono Rule.** Any dollar figure, anywhere, including inside an input, is Geist Mono with tabular numerals and right-aligned in its row.

## Layout

A sidebar shell with a centered content column. On desktop (768px and up) the sidebar is a sticky, full-height 240px rail with a right hairline; on phone it becomes a top bar with the logo and a 4-column nav grid whose items stack icon over label, switching to icon-beside-label at 640px.

Main content pads 16px on phone, 24px from 640px, and 40px from 768px (40px vertical on desktop, 24px on phone). Each page centers a single column: 672px for Process and Ask, 768px for Saved receipts and Check requests, and 1152px for a receipt's detail, which splits into photo and record columns (5:6) from 1024px with the photo sticky.

Every page opens the same way: title, muted one-line description, a hairline, 24px of space, then the page's primary panel. Panels pad 16px on phone and 20px from 640px; list rows pad 12px vertically. Spacing steps are 4, 8, 12, 16, 20, 24 and 40px; stacked page sections are 32px apart.

**The Watchlist Row Rule.** A saved receipt or request row is a two-column grid: name over date on the left, mono total over its status chip on the right, the chip sitting where a price-change tag would.

## Elevation & Depth

Flat. Depth is tonal: ground, rail, surface and raise step up in lightness, and 1px hairlines draw every edge. Hover lifts a row to the raise tone rather than adding a shadow.

### Shadow Vocabulary
- **Toast drop** (`box-shadow: 0 16px 40px -12px rgb(0 0 0 / 0.8)`): the only shadow, on the error toast that floats above the page.

### Named Rules
**The Hairline Not Shadow Rule.** Surfaces are separated by tone and 1px lines. A shadow appears only on something that floats over content, which today is only the toast.

## Shapes

Square everywhere: 0px radius on buttons, inputs, panels, chips, checkboxes, nav items, the toast and loader marks. Lists use square bullets. Icons are 1.75px outline strokes with square caps and mitered joins at 18px. Status markers and live-activity dots are small filled squares (8 to 10px), never circles. The upload drop zone is the one 2px dashed border. Lines are 1px; the only heavier rules are the 2px scan line and the 2px left rule on the Thinking trace.

## Components

### Buttons
Blunt and flat, like a broker's Buy button.
- **Shape:** square (0px), 1px border matching the fill.
- **Primary:** green fill and border, ground-colored text, 600 weight at 0.875rem, 8px by 16px. Full width on phone where it closes a form (Request check).
- **Hover / Focus:** hover brightens the fill by 10%; focus is the global 2px ink outline offset 2px.
- **Disabled:** raise fill, line border, muted text, not-allowed cursor.
- **Secondary:** transparent with a strong hairline border, medium weight, raise fill on hover; disabled drops to 50% opacity.
- **Destructive:** solid red fill with ground text, used only to confirm a delete inside its red-tinted confirmation strip.
- **Text action:** underlined medium-weight text ("Edit", "Add item", "View saved receipt") for low-stakes actions.

### Chips
- **Style:** flat tinted chip, state color at 15% behind state-colored text, 11px uppercase with wide tracking, 2px by 6px, no border, no radius.
- **State:** green for approved and ready, red for failed and denied, amber for everything else (review, pending).

### Cards / Containers
- **Corner Style:** square.
- **Background:** surface on the ground.
- **Shadow Strategy:** none (see Elevation & Depth).
- **Border:** 1px hairline; internal sections divided by hairlines; lists inside a panel get their own hairline frame.
- **Internal Padding:** 16px, 20px from 640px.
- **Status band:** a receipt card carries a full-width band under its header, amber tinted with the issue list or green tinted "All checks passed".

### Inputs / Fields
- **Style:** recessed into the panel, ground fill, strong hairline border, square, 6px by 8px, 0.875rem ink text, muted placeholder. Native controls render dark with green accents.
- **Focus:** the global 2px ink outline.
- **Amounts:** money inputs are mono.

### Navigation
- **Style:** four links with icons. Inactive is muted text on a transparent border; hover raises the background and inks the text. The current item gets the raise fill, a strong hairline border, ink text and a green icon.
- **Mobile:** a 4-column grid under the logo, labels at 0.75rem stacked below icons.

### Order Ticket (signature)
The check request form's footer: a muted "Check for" label over the total in hero mono, ink while incomplete and green once the request is ready, fading up 3px each time it changes (600ms, ease-out-expo). The green Request check button sits beside it on desktop and below it full width on phone.

### Loaders
- **Scan loader:** a miniature receipt of grey bars inside a strong-hairline frame, a 2px green line sweeping top to bottom (1.6s, alternating).
- **Squares loader:** three 10px green squares blinking in sequence.
- **Live step trace:** in Ask, each step gets a small square marker; the current one is green and blinking, finished ones are muted.
- All motion is behind `prefers-reduced-motion: no-preference`.

### Toast
An error toast at the bottom (full width with 16px gutters on phone, 384px at the right from 640px): surface fill, 60% red border, a 10px red square marker, the drop shadow, sliding up 8px in 200ms.

## Do's and Don'ts

### Do:
- **Do** set every amount in Geist Mono with tabular numerals, right-aligned.
- **Do** put a row's total on the right with its status chip beneath it.
- **Do** keep every corner square (0px), including new controls and markers.
- **Do** separate surfaces with the ground, rail, surface, raise ladder and 1px hairlines.
- **Do** use green for the primary action and good states only, amber for review, red for failure and destruction.
- **Do** grey out a disabled primary button instead of dimming its green.
- **Do** design at 390px first, then let the sidebar and side-by-side layouts arrive at 768px and 1024px.
- **Do** guard every animation with reduced-motion.

### Don't:
- **Don't** add a light theme or light surfaces.
- **Don't** round corners, use pill shapes, or draw circular status dots.
- **Don't** use navy cards, a purple accent, glows or rounded tiles.
- **Don't** add shadows to panels or cards; only an overlay like the toast gets one.
- **Don't** introduce a second action color or use state colors as decoration.
- **Don't** set an amount in the proportional sans.
