# U20.1 merge map: one studio, from three tools to one

Sources, all read-only:
- **H** = dbf-hangar working tree.
- **E** = DBF-Combined `origin/main` e7170dee, path `redesign/site/`.
- **O** = OpenCAEModel `origin/main` 2835092.

All three sources were readable. D139 limits deletions to dbf-hangar. Anything in E or O is marked "their repo" and can only go if its owner agrees.

## Feature table

| # | Feature | Hangar Studio | Explorer | OpenCAE | Becomes | Deleted with it | Effort |
|---|---|---|---|---|---|---|---|
| 1 | 3-D plane view with part tree and part panel | H `viewer/vp/scene.js`, `ui/tree.js`, `ui/inspector.js` (U19.1 B1-B2) | E `viewer.js` (817 lines), `model.js`, `#aircraft` | O `ui/viewport.py`, dashboard 3-D (`web/dashboard/`) | Design | E `viewer.js`, `model.js` (their repo) | easy |
| 2 | See inside, structure only, exploded | H x-ray (B3), explode (B4) | E `viewer.js` modes inside / structure / exploded | — | replaced by the existing Design x-ray and explode | E mode code in `viewer.js` (their repo) | easy |
| 3 | Fasteners view, cruise/hover attitude switch, ground-kit switch | — | E `viewer.js` (fasteners view, attitude) | — | dropped (isolate and the type filter cover fasteners; attitude comes back only as a mechanism in the timeline) | — | easy |
| 4 | Vendor link per part | none (the URLs exist in H `designs/concept-a/plane.yaml` bom `url`) | E `viewer.js` part panel ("vendor page") | — | Design (one inspector line) | — | easy |
| 5 | Measure, view cube, colour by status | H `vp/measure.js`, `ui/viewcube.js`, `vp/status.js` (B6b, B8) | — | O ribbon `View` | Design (kept) | — | — |
| 6 | Edit, validate, propose; move and apply | H `modes/edit.js`, `modes/move-apply.js`, `ui/applybar.js` | — | O parameter sheet (`ui/drone/workspace.py`) | Design (edit layer); the O sheet is replaced by PDL plus `opencae-inputs.yaml` (D93) | — | — |
| 7 | Compare two designs | H `modes/compare.js` (its own mode) | — | O `Iterations` tab, `compare` / `iterate` commands | Design (a split-view switch; also used by U20.3 to compare a branch with main) | Compare as a separate mode: its `index.html` section and the `MODES` entry in `app.js` | easy |
| 8 | Scorecard with check rows | H `ui/scorecard_rows.js`, side tab | E `#status` partly | O `Results`, `Audit` tabs, `checks` command | Design (kept) | — | — |
| 9 | Proof chain (claims graph) | none in the viewer; data in H `designs/*/claims.yaml`, gate T9 | E `proofs/` (with 3d-force-graph vendored), `make_proof_embed.py`, `#proof` | — | replaced by the T9 scorecard rows; the inspector lists the claims that touch the selected part (no graph library) | E `proofs/`, `make_proof_embed.py` (their repo) | easy |
| 10 | Mechanism playback | H `ui/timeline.js` (the T6 sweep; the Physics tab was folded in, D97) | E `replay.js` linkage, `assets/sims3d/linkage.json` | O Motion mode, `run kinematics`, hub `Motion` tab | Design timeline (kept) | E linkage replay (their repo) | — |
| 11 | Stress results table | H `modes/stress.js`, `core/hangar/fea.py` | E `#structures`, `fea-view.js`, `data/fea-hub.js`, `data/fea-arm.js` (Dillon's `fea_hub.py`) | O `run structural`, `Contours` tab | Analysis | Stress mode renamed (no deletion) | easy |
| 12 | Stress route (how a run is made) | H old route `fea.py` plus `opencae_runner.py` (464 lines), `/api/fea`, `/api/fea-setup`, the fea dialog in `edit.js`; new route `ops/opencae.py` `opencae.run` structure (U18.1) | — | O `drone/analyses/structure.py` | Analysis via `opencae.run` only, if Vaibhav confirms Q-V1 | H `opencae_runner.py`, the fea-route parts of `fea.py`, `/api/fea*` routes, `feaDialog`/`feaSetup` in `edit.js` | hard |
| 13 | 3-D colour map of a result (stress, Cp) | — (colour by status only) | E `fea-view.js` utilisation maps | O `Contours` tab, hub `3D & Contours` | Analysis, as a link-out to the OpenCAE Results hub for now (Q-V4) | — | hard |
| 14 | OpenCAE propulsion, mass, CFD, flight checks | H `opencae_rows.py` (tier-2 rows), `opencae_export.py`, `opencae_cli.py` | — | O `drone/analyses/*.py`, `run` command | Analysis (rows already exist; add a Run button that calls `opencae.run`) | — | easy |
| 15 | Thermal and modal runs | — | — | O `run thermal`, `run modal` (README "What is new") | dropped, unless Q-V2 says the plane needs them | — | — |
| 16 | Typed command console (67 commands) | — (the `plane` CLI and MCP, `/api/op`) | — | O `ui/console.py`, `ui/console2/`, `engine/cmd_*.py` | replaced by the `plane` CLI/MCP; the console stays inside OpenCAE (Q-V3) | — | — |
| 17 | General FEA workbench (geometry, mesh, boundary conditions, ribbon) | — | — | O `ui/main_window.py`, ribbon pages | dropped from Studio (stays in OpenCAE as an external GPL program) | — | — |
| 18 | Cutting, grasp, gripper motion | — | — | O `cutting/`, `grasp/`, `engine/cmd_cutting.py`, `cmd_grasp.py` | dropped (not about the plane) | — | — |
| 19 | Flight and landing simulations (SITL AR-015, landing AR-014, neutral-point check) | `sitl` adapter, report-only (§1b) | E `#sims`, `make_sims_view.py`, `make_replays_view.py`, `replay.js`, `assets/sims3d/*.json` | O `Flight` tab, hover replay | Analysis, as check rows or claims first (Q-D4); 3-D replay later or dropped | E sims page and scripts (their repo) | hard |
| 20 | BOM and cost ($1,997.94 against $2,000) | H `ui/bom.js` (mass only, side tab) | E `#bom`, `sync_bom_a.py`, `sync_bom_tab.py` | — | BOM/Budget (U20.2) | H `ui/bom.js` and the BOM side tab in `index.html`; E BOM tab and sync scripts (their repo) | hard |
| 21 | Subsystems and mass | H tree groups, mass in the inspector | E `#subsystems` | O `mass` analysis | replaced by Design tree groups plus BOM/Budget totals | — | easy |
| 22 | Build guide (stages) and build film | — | E `#build`, `make_build_guide.py`, `assets/animation/build/` | — | Build (stages play the existing explode by stage) | E build page and script (their repo) | hard |
| 23 | Engineering drawings (60) and general arrangement | — | E `assets/drawings/`, `make_drawing_gallery.py`, `#fig-ga` | — | Build (links per stage, Q-D5) | — | easy |
| 24 | Renders gallery (30), "how it flies" explainer | — | E `assets/renders/`, `#renders`, `#how-it-flies` | — | dropped (generated output, §1c J3) | — | — |
| 25 | Decision page (D-182, morph chart, 43 concepts, K09-L trade) | — | E `#decision`, `make_morph_sketches.py`, `data/concepts.js` | O K09-L website | dropped from Studio; already `knowledge/` (U2.2) | — | — |
| 26 | Status and open items | H `modes/ledger.js` | E `#status`, `sync_status_a.py` (hand-edited lists) | O `status` command | Ledger | E status tab and script (their repo) | easy |
| 27 | Weekly updates | H `modes/updates.js`, `viewer/updates/` (static page), the `updates` key in `core/hangar/index.py` | — | — | dropped (D139 dropped the weekly record; Tristan to confirm) | H `updates.js`, `viewer/updates/`, the index `updates` key and its tests | easy |
| 28 | Team, docs, bibliography, how to use the repo | — | E `#team`, `#docs`, `data/bibliography.html` | O README | dropped (roles in §1c, owners in the ledger, docs in README and `knowledge/`) | — | — |
| 29 | Results hub and run history across projects | H design list | — | O `web/hub/`, `History` tab, `hub` command | replaced by the Studio design list plus git history and baselines | — | — |
| 30 | Data regeneration | H `plane build-index`, `index.json` | E `make_index.py` (copies `app.html` into `index.html`) plus 8 `make_*`/`sync_*` scripts | O `web/build.py` | replaced by `plane build-index` | E scripts (their repo) | — |
| 31 | Public read-only site | H Pages build | E Pages (`index.html`) | O `open_website.bat` (K09-L) | Design etc. on the hangar Pages build (U20.3) | E Pages (their repo) | easy |
| 32 | Light/dark theme, UI-review mock-ups | — | E `site.js` theme, `ui-review/` | — | dropped | — | — |

## Studio modes after the merge (5)

1. **Design**: 3-D view, tree, inspector (with vendor link and claims), scorecard, mechanism timeline, explode, x-ray, measure, edit/move/apply, and a compare split view.
2. **Analysis** (Physics plus CAE): stress, OpenCAE propulsion/CFD/flight rows with a Run button, and flight/landing sim rows. Links out to OpenCAE for contour fields.
3. **BOM/Budget**: priced BOM tied to the parts, totals per subsystem against $2,000 (U20.2).
4. **Build**: build stages that play the explode in order, with drawings and clips linked per stage.
5. **Ledger**: open items, decisions and status (takes over the Explorer's status page).

## Build order for Step 2

1. **Shell subtract.**
   - What: rename Model to Design and Stress to Analysis; fold Compare into Design as a split view; delete the Updates mode.
   - Why first: it is pure subtraction and fixes the shell the other briefs plug into.
   - Deletes: `modes/updates.js`, `viewer/updates/`, the index `updates` key and its tests, the Compare mode entry.
2. **One stress route (hard, blocked on Q-V1).**
   - What: Analysis reads only `opencae.run` results and gets a Run button.
   - Why second: it is the largest deletion, and it settles what Analysis shows.
   - Deletes: `opencae_runner.py`, the old-route parts of `fea.py`, `/api/fea*`, the fea dialogs in `edit.js`.
3. **BOM/Budget (U20.2).**
   - What: cost from the PDL bom, click a row to highlight the part and the reverse, totals against $2,000.
   - Why third: the advisor asked for it explicitly, and the data already exists.
   - Deletes: `ui/bom.js` and the BOM side tab. Needs Q-D2 answered first.
4. **Inspector additions.**
   - What: vendor link and the claims for the selected part.
   - Why here: it is small and replaces the Explorer's part panel and Proofs page.
   - Deletes: nothing in hangar. Adds about 20 lines.
5. **Build mode (hard, blocked on Q-D3).**
   - What: stages from data play the existing explode.
   - Why last: the data has to come first. There is no build-steps key in hangar today, so this needs a schema change with the `migration` label.
   - Deletes: nothing in hangar.

R47 check: briefs 1 and 2 remove more than briefs 3 to 5 add. If Q-V1 blocks brief 2, cut brief 5 down to drawing and guide links only, so the net change stays flat.

## Questions

**For Dillon**
- **Q-D1:** Once Studio covers rows 1, 9, 19, 20, 22 and 26, will the Explorer site and its Pages retire, or stay as yours? Every "their repo" deletion depends on this.
- **Q-D2:** Which file is the source of truth for concept A? Hangar `designs/concept-a` is the 11-18 import (a93f14d). The Explorer is at AM-077, 1.918 kg, D-262+. Which BOM is canonical: `BOM-A.csv` or the hangar `plane.yaml` bom? (Blocks rows 20 and 21.)
- **Q-D3:** Can the build stages become data (for example from `a_build_steps.py`) so hangar can import them, or is the build film video only? (Blocks row 22.)
- **Q-D4:** Should the SITL and landing results, and the stress from `fea_hub.py`/`fea_arm.py`, enter hangar as claims or check rows, or do you need the 3-D replays? (Blocks rows 13 and 19.)
- **Q-D5:** Can the 60 drawings be published from hangar, or are they SOLIDWORKS output that must stay in your repo? (Blocks row 23.)

**For Vaibhav**
- **Q-V1:** Does `opencae run --only structure` on a hangar export give per-part stress and safety factor equal to the old `fea.py`/`opencae_runner.py` route? If yes, the old route goes. (Blocks row 12.)
- **Q-V2:** Can `opencae run` do thermal and modal for a drone project? Hangar's `ANALYSES` list is mass, propulsion, structure, cfd, flight. Does the plane need either? (Blocks row 15.)
- **Q-V3:** Does anyone need typed commands inside hangar Studio, or are the `plane` CLI and your console enough? (Blocks row 16.)
- **Q-V4:** Is the contour and flight data in `results.json` a stable format hangar may read, or should Studio link out to the Results hub? (Blocks row 13.)

## Conflicts and duplicates (R51)

**Duplicates between the three tools**
- **3-D viewers:** three viewers show the same plane, on three different three.js versions: hangar 0.180 (CDN), Explorer 0.170 (CDN), OpenCAE a vendored `three.min.js`.
- **Stress:** four places compute or show it.
  - Hangar `fea.py` plus `opencae_runner.py`.
  - Hangar `opencae.run` structure.
  - Dillon's `fea_hub.py`/`fea_arm.py` in the Explorer.
  - OpenCAE's own Contours tab.
- **Mechanism playback:** three versions: the Studio timeline, the Explorer `linkage.json` replay, and OpenCAE Motion.
- **Flight replay:** two versions: Explorer `replay.js` (SITL) and the OpenCAE Flight tab.
- **Status:** two trackers: the Explorer status page (hand-edited lists in `sync_status_a.py`) and the hangar ledger.
- **Public sites:** two Pages sites.

**Inside the Explorer**
- `index.html` (3,350 lines) and `app.html` (3,339 lines) are near-copies; `make_index.py` makes one from the other.
- `.github/workflows/regenerate-check.yml` checks only `archive/c0`, not `site/`. Its "auto-regen" is manual scripts, so its pages can go stale without any CI failure.

**Data conflict**
- Hangar concept-a and the Explorer's concept A have diverged (237 Explorer commits since the import). Studio would show an older plane than the Explorer (Q-D2).

**Plan conflicts**
- The U20.1 scope names Physics and CAE as two separate modes. D97/B4 already folded Physics into the Design timeline, so this map merges Physics and CAE into one Analysis mode.
- D139 dropped the weekly record, but the existing Updates mode still ships.

## Decisions needed from Tristan
1. Accept one **Analysis** mode in place of separate Physics and CAE modes.
2. Delete the existing **Updates** mode (row 27).
3. Leave **Build** unstarted until Dillon answers Q-D3.
