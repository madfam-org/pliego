---
name: Pliego
description: Paper, ink and one terracotta fold. The landing and the studio of the sheet-hyperobjects platform.
colors:
  paper: "#f6f1e7"
  paper-2: "#efe7d8"
  card: "#fbf8f2"
  ink: "#241f1a"
  ink-2: "#5a5047"
  line: "#d8ccb6"
  terracotta: "#a3472a"
  on-terracotta: "#ffffff"
  valley-blue: "#2a5d9a"
  cut-red: "#b3261e"
  focus: "#1d4f8c"
  paper-dark: "#1c1915"
  card-dark: "#2a251f"
  ink-dark: "#f1ebe0"
  ink-2-dark: "#c9bfb0"
  line-dark: "#4a4137"
  terracotta-dark: "#e88a63"
  on-terracotta-dark: "#1c1915"
  valley-blue-dark: "#8db8ef"
  cut-red-dark: "#ff7b6e"
  focus-dark: "#9cc4ff"
typography:
  display:
    fontFamily: "Iowan Old Style, Palatino Linotype, Palatino, Book Antiqua, Georgia, serif"
    fontSize: "clamp(2.3rem, 5vw, 3.9rem)"
    fontWeight: 600
    lineHeight: 1.05
    letterSpacing: "-0.01em"
  headline:
    fontFamily: "Iowan Old Style, Palatino Linotype, Palatino, Book Antiqua, Georgia, serif"
    fontSize: "clamp(1.7rem, 3vw, 2.3rem)"
    fontWeight: 600
    lineHeight: 1.15
  title:
    fontFamily: "Iowan Old Style, Palatino Linotype, Palatino, Book Antiqua, Georgia, serif"
    fontSize: "1.45rem"
    fontWeight: 600
  body:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "17px"
    fontWeight: 400
    lineHeight: 1.6
  body-studio:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.45
  control:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.9rem"
  label:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.85rem"
  note:
    fontFamily: "system-ui, -apple-system, Segoe UI, Roboto, Helvetica Neue, Arial, sans-serif"
    fontSize: "0.8rem"
rounded:
  sheet: "4px"
  control: "6px"
  item: "8px"
  panel: "10px"
  pill: "999px"
spacing:
  control-gap: "6px"
  field-gap: "12px"
  panel-gap: "14px"
  card-gap: "14px"
  section: "56px"
components:
  button-primary:
    backgroundColor: "{colors.terracotta}"
    textColor: "{colors.on-terracotta}"
    rounded: "{rounded.pill}"
    padding: "10px 22px"
    height: "46px"
  chip:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.pill}"
    padding: "6px 12px"
    height: "34px"
  chip-pressed:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.paper}"
    rounded: "{rounded.pill}"
  panel:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "12px 14px"
  input:
    backgroundColor: "{colors.card}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "5px 8px"
    height: "32px"
---

# Design System: Pliego

Recorded on 2026-12-22 from the shipped code: `apps/web/assets/landing.css`,
`apps/web/studio/studio.css` and `apps/web/studio/src/diagram.js`. Those files are the source; when
they change, this file follows. What the product is and for whom: [`PRODUCT.md`](PRODUCT.md) (draft).

## Overview

**Creative North Star: "The sheet on the table."**

Everything looks like a sheet of paper lying on a table under one light: warm off-white stock, dark
brown ink, hairline edges, one terracotta accent. The paper object is the only thing with colour and
depth of its own; the interface around it stays flat and quiet.

The landing persuades with space, a serif and one folding sheet drawn in CSS. The studio is a tool:
denser, 15 px, native form controls, three columns around the paper. Both use the same palette, the
same two type families and the same drawing conventions for folds and cuts.

**Key characteristics:**

- Paper and ink, light and dark, chosen by the system setting. There is no theme switch.
- One accent, terracotta, for the main action and for what is current.
- Origami and die-line conventions carry meaning: a dashed blue line is a valley fold everywhere.
- No webfonts, no images in the interface, no third-party request, no inline style or script (CSP).

## Colors

Warm neutrals with one accent, plus the line colours of a crease pattern.

### Primary

- **Terracotta** (`#a3472a`, dark `#e88a63`): main button, play button, current item's border, status
  chip, slider fill, links on the landing. It is also the mountain-fold colour.

### Secondary

- **Valley blue** (`#2a5d9a`, dark `#8db8ef`): valley folds and fold marks. Never a button.
- **Cut red** (`#b3261e`, dark `#ff7b6e`): cut lines only.

### Neutral

- **Paper** (`#f6f1e7`, dark `#1c1915`): the page.
- **Second paper** (`#efe7d8` in the studio, `#ede4d3` on the landing): top bar, status bar, hover.
- **Card** (`#fbf8f2`, dark `#2a251f`): panels, controls, notices.
- **Ink** (`#241f1a`, dark `#f1ebe0`) and **second ink** (`#5a5047`, dark `#c9bfb0`): text, support text.
- **Line** (`#d8ccb6`, dark `#4a4137`): every border.

### Named rules

**The Light Sheet Rule.** A crease pattern is always drawn on light paper, in both themes. A sheet
shows its stock as a 16 % tint of its colour (`sheetTint` in `diagram.js`), so every fold and cut
line keeps at least 3:1 on any stock. The legend's samples sit on the same paper.

**The Line Code Rule.** Colour never works alone: mountain is dash-dot, valley dashed, score dotted,
perforation short dashes, cut and outline solid.

## Typography

**Display font:** Iowan Old Style, then Palatino and Georgia. **Body font:** the system sans.

**Character:** a bookish serif for names and headings, the reader's own interface font for the rest.

- **Display** (600, `clamp(2.3rem, 5vw, 3.9rem)`, 1.05): the landing's one H1.
- **Headline** (600, `clamp(1.7rem, 3vw, 2.3rem)`, 1.15): landing sections.
- **Title** (600, 1.45rem): the object's name in the studio; panel headings use the same serif at 1rem.
- **Body** (400, 17 px / 1.6 on the landing, 15 px / 1.45 in the studio): at most 36em or 60ch, which is about 80
  characters a line.
- **Notes** (0.8 to 0.85rem, second ink): hints, counts, units. Changing numbers use tabular figures.
- **Serif italic**: only for the word *pliego*, step captions and step notes.

## Layout

- **Landing:** 1160 px container, 24 px gutters (16 px under 560 px), 56 px sections divided by a
  hairline. Hero in two columns, one under 900 px with the copy first. Section links hide under 560 px.
- **Studio:** catalog and parameters, the paper, controls and steps and export
  (`minmax(220px, 280px) 1fr minmax(240px, 300px)`), 14 px gaps. Two columns under 1080 px; one under
  760 px, the paper first.
- From 761 px the paper and the status bar are sticky: the paper stays in view while its parameters
  and steps change.
- The viewer has a definite height (`clamp(360px, 62vh, 760px)`), and the 3-D camera frames the
  object by the narrower of the two fields of view.

## Elevation & Depth

Nearly flat. Depth belongs to the paper object, which has a real light, shadow and table.

- **Panel** (`0 1px 0 rgba(60,40,20,.06), 0 6px 18px -10px rgba(60,40,20,.35)`): studio cards and the
  status message on a phone.
- **Card on the table** (`0 18px 40px -30px` of the shadow ink): the landing's definition card.

## Shapes

- 4 px on anything that reads as a sheet (landing cards), 6 to 10 px on controls and panels, full
  pills for buttons and chips, circles for the transport.
- **Dog-ear:** the landing's ladder cards have one 18 px folded corner, top right.
- **Fold marks:** short dashed valley-blue marks at the top and bottom margin of the definition card.
  A crease never crosses text.

## Components

### Buttons and chips

- **Primary:** terracotta pill, 46 px, one per view. **Ghost:** ink outline, same size.
- **Chip:** the studio's button. Toggles use `aria-pressed`, and pressed is ink on paper inverted.
- **Transport:** 40 px circles; play is the terracotta one. All are disabled when the object has
  nothing to play.
- **Focus:** 3 px outline in the focus colour, never removed. **Disabled:** 50 % opacity.
- **Touch:** on a coarse pointer every control is at least 44 px tall.

### Cards and panels

Card colour, 1 px line border, 12 by 14 px padding in the studio. A panel is a labelled section with
a serif heading. No nested cards.

### Inputs

Native `select`, `range`, `checkbox`, `search` and `text`, each with a visible label. Values sit at
the right of the label and never wrap.

### Notice, busy chip and status message

- **Notice:** above the paper, terracotta 1 px border on all sides, announced politely. It says what
  happened and offers "Try again" when trying again can help.
- **Busy chip:** "Loading…" over the paper while a document is on its way.
- **Status message:** in the status bar, or a floating card on a phone. News clears after 6 seconds.

### Catalog

A search field, a count and a scrolling list of rows: 56 px crease-pattern preview, name, summary
clamped to three lines. Previews load as the list scrolls.

### Crease pattern

SVG with presentation attributes, so the downloaded file looks like the one on screen.

### Motion

The hero sheet folds over once (4.6 s) and rests half open. The studio animates only the paper. Under
`prefers-reduced-motion` the page is still and the hero shows its resting pose.

## Do's and Don'ts

### Do

- **Do** keep every string in four languages (en, es, fr, pt); a test enforces it.
- **Do** say "incubating" wherever the product presents itself, until its owner changes its status.
- **Do** clear the paper when an object fails to load: never show one object under another's name.
- **Do** check new line or sheet colours against the 3:1 test in `apps/web/test/studio-shell.test.mjs`.

### Don't

- **Don't** use valley blue or cut red as decoration: they mean fold and cut.
- **Don't** mark a card or a notice with a coloured stripe on one side.
- **Don't** add webfonts, inline styles, or third-party scripts.
- **Don't** loop an animation beside text.
- **Don't** redraw crease lines per theme; draw them on light paper.
