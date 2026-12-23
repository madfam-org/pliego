# Pliego

> Boundary: public repository. It carries the platform mechanism and sanitized context only;
> operational detail lives in MADFAM's private ops repository. See
> [`docs/PUBLIC_REPO_BOUNDARY.md`](docs/PUBLIC_REPO_BOUNDARY.md).

**Status: incubating, first deploy live** — the landing at <https://pliego.madfam.io/>, the studio at
<https://pliego-app.madfam.io/studio/> and the API at <https://pliego-api.madfam.io/api/v1/catalog>
(all answering on 2026-10-10). Production changes only when a build is dispatched; merges do not
auto-deploy. [`docs/HONEST_STATUS.md`](docs/HONEST_STATUS.md) is the single truth for what works today.

*Pliego* (Spanish): a sheet of paper folded in the middle — the printer's sheet that, folded and
cut, becomes a book's signature.

Pliego is MADFAM's platform for **sheet hyperobjects**: origami, kirigami, papercut, pop-up and
paper engineering, book structures and interactive paper dioramas — parametric, fabricable (cut,
score and fold files for laser cutters, plotters and print), and simulated with **real paper
physics**: the stiffness, grain, crease memory and springback of the actual paper stock.

- **Kernel** (`packages/kernel`, Python, standard library only) — authors and verifies flat sheets,
  crease patterns, cuts, pop-up mechanisms and fold programs.
- **Engine** (`packages/engine`, JavaScript, zero dependencies) — rigid kinematics plus compliant
  XPBD physics, in the browser and in Node.
- **Commons** — [`sheet-hyperobjects`](https://github.com/madfam-org/sheet-hyperobjects), mounted at
  `projects/`: from turning a page to whole interactive dioramas.

Start with [`docs/strategy/architecture.md`](docs/strategy/architecture.md) and the contract
[`docs/spec/v1/sheet-document.md`](docs/spec/v1/sheet-document.md).

## Working here

```bash
git clone --recurse-submodules https://github.com/madfam-org/pliego   # projects/ is the commons
python3 -m pytest packages/kernel/tests -q                             # kernel (stdlib only)
node --test packages/engine/test/*.test.js                                      # engine (Node >= 20)
python3 -m unittest discover -s scripts/qa/tests -v                    # compliance lanes
```

CI: `ci.yml` on every pull request (guards, compliance, kernel, stocks, engine, web, local MCP,
API with the strict prerender, manifests, secrets); `image.yml` builds the production image (no push) and boots it
on every pull request that can change it; `nightly.yml` runs daily: the whole corpus through
`pliego-spec`, then the simulation matrix on every third document (informational). The table is in
[`docs/HONEST_STATUS.md`](docs/HONEST_STATUS.md) and the lane rules in [`AGENTS.md`](AGENTS.md).

Agents and contributors: read [`AGENTS.md`](AGENTS.md) first (doctrine, ownership, lanes), then
[`CONTRIBUTING.md`](CONTRIBUTING.md). Security reports go through GitHub's private vulnerability
reporting ([`SECURITY.md`](SECURITY.md)). Which MADFAM service owns which capability:
[`ECOSYSTEM.md`](ECOSYSTEM.md).

## Licences

- Platform code: AGPL-3.0-only © Innovaciones MADFAM S.A.S. de C.V. ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
- Documentation: MIT.
- Commons objects (`materials/*`, `projects/*`): CERN-OHL-W-2.0 (owner ruling,
  2026-10-10) ([`docs/licenses/`](docs/licenses/README.md)).

## Capability inventory

[Capability inventory](docs/capability-inventory.json) lists source-reviewed user tasks, entry points and supporting implementation. Coverage is partial.
