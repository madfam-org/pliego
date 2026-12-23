# Product

> **DRAFT, 2026-12-22.** The owner has ruled on the four lines marked *(owner, 2026-12-23)*: the first
> audience, the landing's second action, the accessibility standard and the tone. The owner has not
> reviewed the rest: each of those lines restates something this repository already says, with its source named
> after it, and is not a ruling.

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

**First audience: makers**, people who have a cutter, a plotter or a printer and want to make the object.
Packaging designers come second. *(owner, 2026-12-23)*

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

On the landing, the first action is to open the studio. The second is to go straight to one real object
folding in the studio. *(owner, 2026-12-23)* **Not built yet:** the second button is still "Why “pliego”?",
and which objects the landing may show is an open question below.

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

## Tone

Plain, precise, hands-on. *(owner, 2026-12-23)*

## Accessibility and languages

- English, Spanish, French and Portuguese at parity, enforced by a test. *(i18n-parity)*
- Keyboard operation with native controls, reduced motion respected, light and dark. *(studio, landing)*
- The standard to hold is WCAG 2.2 AA. *(owner, 2026-12-23)* It is the target, not a claim that Pliego meets
  it: nobody has tested the landing or the studio with a screen reader yet.

## Open question for the owner

- Which real objects may the landing show? The second action above waits for this answer.
