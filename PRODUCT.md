# Product

> **DRAFT, 2026-12-22, not yet read by the owner.** Every line restates something this repository
> already says; the source is named after it. Nothing here is a ruling. Where the repository says
> nothing, the line is an open question at the end.

## Platform

web

## Register

- Landing (`apps/web/index.html`): persuade.
- Studio (`apps/web/studio/`): operate.

## What it is

MADFAM's platform for **sheet hyperobjects**: origami, kirigami, papercut, pop-up and paper
engineering, book structures and interactive paper dioramas. Objects are parametric, can be made
(cut, score and fold files) and are simulated with real paper physics. *(README, architecture)*

A sheet hyperobject is described by its flat sheet plus the program that folds it. The crease pattern
is the source; the fold is the product. *(architecture §1)*

## Status

Incubating: in development, not yet a product. The landing, the studio and the API are online.
Production changes only when a build is dispatched. *(README, HONEST_STATUS, landing)*

## Users

The repository names uses, not personas:

- people who make the object: laser cutters, drag-knife plotters, print. *(landing, "Cut, score, fold")*
- people who fold from step-by-step diagrams in four languages. *(landing)*
- developers and other platforms that read the catalog and documents through the API. *(architecture §2)*

## What people come to do

1. Find an object in the catalog and see it fold. *(studio)*
2. Change its size, paper and mode, and watch the paper respond. *(studio)*
3. Take the files away: SVG, DXF, PDF, HPGL, GLB, FOLD, or a ZIP with the document, its cut files
   and its values. *(HONEST_STATUS)*
4. Share a link to that exact object. *(studio)*

## Place in the family

Third hyperobject platform, beside Yantra4D (solid parts) and Fashion Cabinet (garments). Each owns
its domain and the others reference it. Solid hardware is never modelled here. *(architecture §2)*

## Principles

- The studio says what works and what does not; `docs/HONEST_STATUS.md` is the single truth.
- Traditional models are credited to their traditions, papercut traditions to their communities.
  *(landing)*
- The same document and the same gestures give the same motion. *(landing, engine)*
- Free software: the code is AGPL-3.0-only, the commons CERN-OHL-W-2.0. *(README)*
- No prices in this repository. *(architecture §2)*

## Accessibility and languages

- English, Spanish, French and Portuguese at parity, enforced by a test. *(i18n-parity)*
- Keyboard operation with native controls, reduced motion respected, light and dark. *(studio, landing)*
- Target recorded for interface work: WCAG 2.2 AA. *(proposed here, not stated elsewhere)*

## Open questions for the owner

1. Who is the first audience: makers, teachers, paper engineers, packaging designers?
2. What should a first visitor do on the landing besides opening the studio?
3. Is WCAG 2.2 AA the standard to hold?
4. Which tone words describe the brand? The repository has none.
