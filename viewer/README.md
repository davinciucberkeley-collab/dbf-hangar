# Viewer

Static site that displays every design in `designs/` with no per-design HTML. It only reads generated data.

![Plane Studio, Designs mode](docs/screenshot.png)

```
plane build-index --out viewer/data
python3 -m http.server -d viewer      # http://localhost:8000  (opens the home page; the app is index.html#m=designs)
```

`viewer/data/` is a build output (gitignored). Adding a design means adding `designs/<name>/plane.yaml` and re-running `build-index`; the viewer picks it up.

## Data contract (`data/`)
- `index.json` (v2): `{version: 2, generated_at, designs, scorecards, mechanisms, ledger}`. Each design is `{id, name, status, morphology, links, accepted, mass_g, cg_mm, glb, scorecard, mass, mechanisms, fea, tiers:{"0":"PASS",...}, error}`; `links` is the design's optional `[{label, url}]` list exactly as written, or null; the viewer shows each in the design header, as a link (new tab, rel noopener) only when the url is http(s), otherwise as text. A non-null `error` is shown in place of the model. `scorecards` and `mechanisms` map design id to file; `ledger` holds only `id, kind, status, owner, summary, due, decided_in` in the Pages build (the repo is public). Only the Studio index has `"studio": true`.
- `<id>.mechanisms.json`: per-mechanism sweep steps (`input_deg`, `followers`, `transforms` = component id to 16 numbers, row-major body frame, mm) for the Designs timeline. Designs with articulations but no `mechanisms` block get one `sweep-<joint>` pseudo-mechanism per joint.
- `<id>.fea.json`: per printed part stress-check result (`status`, `up_to_date`, `worst`) for Stress mode.
- `<id>.glb`: metres, y-up, one named node per component (node name = component id).
- `<id>.scorecard.json`: `{design_id, accepted, tiers:[{tier, name, status, results:[{check_id, status, message, criterion, data}]}]}`. A result whose `data.pair` is two component ids highlights both on click.
- `<id>.bom.json`: priced BOM (rows, subsystem totals, cap, MVP cost, build attempts, `verified_count` / `unverified_count`; each row carries `verified`, the plane.yaml `{by, date, method, evidence}` record or null) for BOM/Budget mode, which marks each row verified or `-`; absent when the design has no BOM.
- `<id>.claims.json`: the claims (id, title, status, part ids, and the claims graph's value, limit `{op, value}`, margin, margin_abs, unit, each null when absent; plus `computed_status`, the graph's PASS/FAIL/PROPOSED/STALE from the same run as those numbers, which the inspector shows with them and labels the stored `status` as `stored: X` only when it differs; margin is a signed fraction of the limit, negative fails, or a plain distance when `margin_abs`) that name parts, for the inspector; absent when the design has no claims.yaml.
- `<id>.build.json`: build stages `{step, id, title, line, check, tool, parts}` from `assembly.sequence` for Build mode; absent when the design has no assembly.
- `<id>.parts.json`: `{design, root, parts, attachments}`; each attachment is `{label, parent, child, method, rated_load_n (N), rating_basis, connection, seat}`, the last five copied from the design unchanged (null when the design does not record them). The inspector's Joints list reads them.
- `<id>.mass.json`: `{mass_g, cg_mm, inertia_gmm2, per_component:[{id, mass_g, cg_mm}]}`.
- `branches.json` and `branches/<slug>/index.json`: read-only views of teammates' branches that change designs/ (written by `plane build-branches --out viewer/data`); absent when there are none.
Branch designs (from branches.json) appear in the design popover under the Branch menu and in Compare as `<slug>:<design id>`; they are read-only, and Compare links accept `main:<id>` for main.

## Home page and tools
- A bare address (no `#`) opens `home.html`, the hangar home page, on the Pages root and on `plane studio`. A link with `#m=...` or `#d=...` opens the app, `index.html`.
- The default design is `concept-a-reborn`; if it does not load, the first design that does.
- Dark theme unless the visitor chose light with the switch (`theme.js`).
- Every page reads the files from `plane build-index`: `data/index.json`, `<id>.glb`, `.mass.json`, `.parts.json`, `.bom.json`, `.claims.json`.
- The home page shows each design's own GLB from `data/<id>.glb`. Concept A keeps its hero model with materials, `reel/assets/concept-a.opt.glb`, as a listed Concept A extra (D173).
- The tool list is `viewer/tools.js`, one entry per tool. `{d}` is the design id and `only` limits an entry to some designs.
- `extra: true` marks the Concept A extras: simulations, proof chain, decision story, pictures, build film, flight film, team reel and Explorer. They show only for `concept-a-reborn` and `concept-a`, tagged "Concept A". The other tools are core tools.
- Stress analysis opens Studio's Stress mode (`index.html#m=stress`).
- Film and pictures read `viewer/film/concept-a.json` and `viewer/pictures/concept-a.json`, which point at the DBF-Combined Pages site.
- The home lede is fixed text for Concept A; the index has no description field.
- `viewer/xp/` and `viewer/reel/` are copies from DBF-Combined; see `PROVENANCE.md`. Do not edit them by hand.

## Features
One app, Plane Studio, with five tabs: Design (3D view with click-to-highlight, CG marker, scorecard with FAIL rows first; an Explode slider pulls the plane apart by assembly level, and designs with mechanisms get a timeline under the model that plays the sweep on the real parts, also while exploded; old `#m=physics` links open it; a Compare switch beside the tabs opens a split view (two viewports plus table of mass, CG, tiers and key numbers)), Analysis (per-part stress-check results; replaces the OpenCAE dashboard), BOM/Budget (priced rows tied to the parts, totals vs the program cap), Build (pick a stage with the slider or the list: parts added later are hidden, the stage's own parts are highlighted, with the stage's text, check and tools; from `assembly.sequence`, no drawings) and Ledger (filterable). Sidebar with text and VTOL-method filters. Deep links: `#m=<mode>&d=<id>` or `#m=compare&a=<id>&b=<id>` (`#d=<id>` and `#a=<id>&b=<id>` still work). Each mode is `modes/<id>.js`; shared helpers are in `lib.js`.

`plane studio` serves this same page from your computer, and it opens the home page first; `index.json` then has `"studio": true`, which loads `modes/edit.js` (new, copy, edit and save through `plane design set` with a kind and a why, validate, propose a PR, import, check, stress run, download) through a local API. The GitHub Pages copy is the same app without it: no element with `data-edit` exists there.

three.js 0.160.0 loads from cdn.jsdelivr.net, so the page needs network access. Deployed by `.github/workflows/pages.yml`.
