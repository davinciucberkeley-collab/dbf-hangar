# Q-V1 (and Q-V2 to Q-V4): stress route, thermal/modal, console, results format

Scout: W35-S4. Checked 2026-12-08. Base: dbf-hangar origin/main 1f08248 (scout run); main now at df3b556 (another commit, plans only).

## Sources and state

- OpenCAE local clone `C:/Users/trist/OpenCAEModel-main`: HEAD 620a11c, clean (`git status --short` empty after all runs).
- `git fetch -q` run. origin/main is 2835092, 67 commits ahead (`git rev-list --count HEAD..origin/main` = 67; 227 files changed).
- `opencae/drone/analyses/structure.py`: identical at HEAD and origin/main (`git diff --stat` empty).
- `opencae/cli.py` +162 lines and `opencae/drone/pipeline.py` +6 lines (snapshot call only) differ. Origin was read with `git show origin/main:<path>`.
- Tools: ccx 2.23 at `C:/Users/trist/.conda/envs/opencae/Library/bin/ccx.exe`; gmsh 4.15.2; python `C:/Users/trist/.conda/envs/qt_test/python.exe` (from `python -m opencae doctor --json`, run 2026-12-08).

## Facts

### 1. What each route computes (structure)

Old route (hangar `core/hangar/fea.py`, `core/hangar/opencae_runner.py`):
- Solver: CalculiX through OpenCAE's own session/deck code (`opencae_runner.py:116-229` session route; `:330-443` direct route with Gmsh C3D10 mesh).
- Parts: STRUCTURAL types (`fea.py:109`) with manufacturing `3d-print-fdm` (`fea.py:251-257`, `MATERIALS` at `fea.py:42`).
- Load cases (`fea.py:~300-340`, `plan()`): `landing` = drop-test joint forces and moments from `sim.joint_load_cases` (`fea.py:99-102`, `sim.py:427`), each joint at its largest force; `thrust` = hover at full thrust held at the root (every motor at `max_thrust_n` plus gravity). Both x `ultimate_factor` 1.5 (`standards/design-standards.yaml:55-58`).
- Material: OpenCAE `db_petg_um`, fallback record `fea_material_printed_petg` = E 1939 MPa, nu 0.38, density 1270 kg/m3 (`design-standards.yaml:64-68`).
- Allowable: `fea_allowable_printed_petg_mpa` = 12.6 MPa (`design-standards.yaml:59-63`; source UltiMaker TDS, mean minus 1 SD of the Z tensile value).
- Interfaces: contact within 0.5 mm, then 1.5 mm (`fea.py:43`, `:155-166`); singularity band 2.0 mm (`design-standards.yaml:69-72`).
- Per part, per case: peak von Mises away from clamps (MPa), peak at clamp edges, max displacement (mm), equilibrium check, PASS/WARN/FAIL. SF = allowable / peak-away (`fea.py:448`). A case with a coarse mesh (element > 2 x wall) or a part moving > 2 % of its size is SKIP "NOT CHECKED" (`fea.py` `judge()`, `:417-441`).
- Units: mm, N, s; stress MPa.

New route (`core/hangar/ops/opencae.py` -> `opencae_cli.py` -> `opencae_export.py` -> OpenCAE `python -m opencae run`):
- Solver: CalculiX via OpenCAE `drone/analyses/structure.py` (origin): `_solve` `:171-193`; mesh `_mesh_limited` `:148-159`, max 40 000 elements (`:27`), C3D10.
- Parts: role `arm` for every type except fixed_wing (`structure.py:265-266`); the export maps `boom` -> `arm` (`opencae_export.py:23`). Role `wing` only for fixed_wing (`structure.py:265`).
- Load cases: one case, thrust only. Load = load_factor x thrust_max_n x rotors on the arm, along the rotor axis on the 40 surface nodes nearest the motor (`structure.py:223-233`, `LOAD_NODES` `:30`). Root end fixed over 6 % of length (`:29`, `:217`). No landing case.
- Load factor: `analyses.structure.load_factor` = `ultimate_factor` 1.5 (`opencae_export.py:176`, `:208-211`).
- Material: only from sidecar `opencae-inputs.yaml` (`opencae_export.py:38-61`, `:204-207`); needs `youngs_modulus_gpa`, `poisson`, `yield_strength_mpa` (`structure.py:105-125`). Hangar standards have no yield value.
- Stress: 99th percentile of surface von Mises, top 1 % dropped (`structure.py:347-348`). SF = yield / p99 (`structure.py:351`). Max displacement = max |U| on surface (`:352`).
- Output metrics: `safety_factor`, `max_stress_mpa`, `max_disp_mm` (`structure.py:381-384`). Hangar stores the OpenCAE result verbatim at `designs/<id>/opencae/results.json` (`opencae_cli.py:146-147`, `:212-219`).
- Gate: `T2.opencae_structure_sf`, minimum 2.0, source pending (`standards/operations.yaml:83-87`; `opencae_rows.py:94-99`).
- Units: mm, N, MPa, mm.

### 2. Where they differ

| Item | Old (fea.py + runner) | New (opencae.run structure) |
|---|---|---|
| Parts covered | printed (3d-print-fdm) structural parts of any type in STRUCTURAL | role `arm` = boom type; `wing` only for fixed_wing |
| Load cases | landing (drop envelope) + thrust (hover, root held) | thrust only |
| Load source | `sim.joint_load_cases` joint forces/moments | motor thrust x rotors on the arm |
| Material | OpenCAE db_petg_um, else hangar record | sidecar only (none exists) |
| Strength value | allowable 12.6 MPa (hangar standard) | yield (sidecar only) |
| SF definition | allowable / peak away from clamps | yield / p99 surface von Mises |
| Mesh | OpenCAE CAD route or Gmsh direct, element size from wall thickness, 0.5-4 mm | tet mesh <= 40 000 elements, size from volume |
| Clamp model | faces touching the parent joints nearer root | root end band, 6 % of length |
| Validity gates | coarse-mesh and 2 % displacement -> NOT CHECKED | none in the structure analysis |
| Units | mm, N, MPa | mm, N, MPa |

### 3. Coverage on concept-a (designs/concept-a/plane.yaml)

- Morphology: flying-wing tailsitter (`plane.yaml:18-20`), so the new route uses role `arm`.
- Old route records: 28 files in `designs/concept-a/fea/` (avn-001, avn-008, cge-001, cge-003-ll/lr/ul/ur, cge-006, cge-007-l/r, cge-008, fin-003-l/r, fin-005-l/r, ger-001-ll/lr/ul/ur, wng-003-c, wng-004-l/r, wng-005-l/r, wng-008-ll/lu/rl/ru). All are 3d-print-fdm.
- New route candidates: booms cge-002-a, cge-002-b, cge-004 (type boom, `plane.yaml:161-179`, `:227-234`), all `hand-cut`.
- Overlap of the two sets: none.
- Sidecars: `find designs -name opencae-inputs.yaml` returns 0 files.

### 4. Callers and consumers of the old route

- `core/hangar/checks.py:1389-1392`: runs `tier2_fea` (old) and `tier2_opencae` (new) into the same scorecard.
- `core/hangar/index.py:15`, `:133-152` `fea_rows()`: reads `designs/<id>/fea/<part>.json`.
- `core/hangar/studio.py:207-252` (`_job_fea`, `fea_state`), `:473-475` (GET `/api/fea`, `/api/fea-file`), `:536-548` (POST `/api/fea`, `/api/fea-setup`).
- `viewer/modes/stress.js`: the Analysis mode reads `fea.json` fields (status, cases, `safety_factor_at_ultimate`) and opens `feaDialog`.
- `core/hangar/cli.py:288-330` (`plane fea`), `core/hangar/ops/fea.py` (`fea.plan`, `fea.run`, `fea.setup`), `core/hangar/mcp_server.py:125-134`.
- `core/hangar/adapters/opencae.py:12-79`: old adapter (`fea.run`, `fea.find_opencae`).
- Shared, cannot be deleted with fea.py: `core/hangar/adapters/mujoco.py:24` uses `fea.joint_loads`; `core/hangar/opencae_cli.py:15,53-241` imports `fea` for `CONFIG_FILE`, `find_opencae`, `REPO_ROOT`; `core/hangar/sim.py:407` holds the joint load cases that `fea.py` only wraps.
- Gate text: `core/hangar/gates/describe.yaml:117-127` (`T2.fea_strength`).

### 5. Runs on concept-a (throwaway worktree, removed afterwards)

Worktree `C:/Users/trist/wt/qv1` on origin/main, branch `scratch/qv1`; both deleted after the runs (`git worktree list` now shows only the main checkout).

a) New route as committed (origin/main 1f08248):
- Command: `plane opencae run designs/concept-a --analyses structure --json` (OPENCAE_CLI_PYTHON = qt_test python, OPENCAE_CLI_ROOT = local clone).
- Result: `ok: false`, `error: internal`, message `AttributeError: 'str' object has no attribute 'get'`. Traceback: `core/hangar/opencae_export.py:82-83` (`status_for` iterates `design.data["bom"]`, which is a mapping with key `items`; the other readers use `bom.items`: `core/hangar/gates/sourcing.py:86`, `core/hangar/index.py:199`). Any run on concept-a fails here, including the default `mass,propulsion`.

b) New route with a scratch-only one-line fix (`opencae_export.py:82` reads `bom.items`; not committed):
- Command: `plane opencae run designs/concept-a --analyses mass,propulsion,structure --json`, 21 s, rc 0, verdict "not ready", OpenCAE head 620a11cb.
- mass: estimate, 1.22466 kg, cg (-19.5, 2.0, 6.5) mm.
- propulsion: not_evaluated, missing 8 sidecar keys (`propulsion.motor.kv`, `r_ohm`, `i0_a`, `prop.ct`, `prop.cp`, `battery.r_int_mohm_per_cell`, `esc.i_cont_a`, `esc.efficiency`).
- structure: not_evaluated, missing `role_materials.arm` (and the materials record). No structure numbers.

c) Old route:
- Command: `plane fea designs/concept-a --part avn-001` (OPENCAE_PYTHON = qt_test, OPENCAE_ROOT = `C:/Users/trist/Documents/OpenCAE-Studio-0.1.0`, OpenCAE 0.2.0, the same version as the committed records).
- Result: rc 0, `avn-001: PASS  landing PASS SF 4.97; thrust PASS SF 47.04`. Landing SF 4.97 matches the committed `designs/concept-a/fea/avn-001.json` (`safety_factor_at_ultimate` 4.97).
- Wall time 1 min 50 s for one part. The full 28-part run was not started: extrapolated about 50 min (inference from one part), above the 15-minute cap.

d) Per-part comparison: not possible. The two routes share zero parts on concept-a, and the new route gives no structure numbers even with the bug fixed, because role_materials and the thrust inputs are missing.

### 6. Q-V2, Q-V3, Q-V4

- Q-V2: OpenCAE origin `opencae/drone/types.py:36`: `ANALYSES = ("mass", "propulsion", "structure", "cfd", "flight")`. Hangar `core/hangar/opencae_cli.py:19` has the same five. Thermal and modal exist only in the general engine (`opencae/engine/cmd_loads.py:321`, `boundary_conditions/resolve.py:454`), not in the drone pipeline.
- Q-V3: Hangar exposes its ops through the `plane` CLI (`plane --help`), the `plane-mcp` server (`core/hangar/mcp_server.py:1-3`, one tool per op) and `POST /api/op/<name>` (`core/hangar/studio.py:3`). OpenCAE's own CLI takes `--json` (`opencae/cli.py`, origin). Whether anyone needs a typed console is not stated in the repo. The merge map's row 16 names OpenCAE's console; it was not opened in this run.
- Q-V4: OpenCAE origin results `pipeline.py:401-402`: top-level keys `project, variant, spec_used, analyses, checks, verdict, generated, storage_bytes`. No version or schema key. The only versioned file is the input `drone.json`, `format` "opencae-drone/1" (`opencae/drone/spec.py:282`, `templates.py:65`). Hangar reads metrics by key (`opencae_rows.py:94-99`) and checks `opencae_head` only; a renamed key raises at read time, with no version guard. The 67-commit gap changed `pipeline.py` only in snapshot code, so the results keys are unchanged here (inference from that diff, not from a full history).

## Verdicts

Q-V1 (structure route: does `opencae run --only structure` match the old route per part?): **NO**. Gaps: (a) coverage: zero shared parts on concept-a; the new route covers booms (`arm`) and fixed-wing `wing`, the old route covers printed structural parts; (b) inputs: no sidecar exists; structure needs role_materials and a yield value, and thrust needs eight propulsion keys; (c) load cases: old = landing + thrust, new = thrust only; (d) SF definition: allowable / peak-away vs yield / p99; (e) crash at `opencae_export.py:82` blocks every run on concept-a; (f) no coarse-mesh or displacement gate in the new route. Inference: the answer stays NO even after materials and propulsion inputs are supplied, because coverage and load cases differ. So the old route cannot be deleted on this evidence, and fea.py cannot be deleted wholesale (section 4).

Q-V2 (can `opencae run` do thermal and modal for a drone project?): **NO**. The drone pipeline has five analyses and neither thermal nor modal. Whether the plane needs them is not answered by the repo.

Q-V3 (is a typed console needed in hangar Studio?): **PARTIAL**. Gap: the need is a judgment the repo does not record. Facts: hangar already exposes its ops via the `plane` CLI, MCP and `/api/op`, so a hangar console would duplicate them (inference).

Q-V4 (is `results.json` a stable format hangar may read?): **NO**. It has no version or schema key; the only versioned file is the input `drone.json`. Stability is not evidenced beyond the diff of the 67 commits, and hangar reads it by key with no guard.

## Side findings

- `core/hangar/opencae_export.py:82` crashes on the current bom shape (`bom.items`); one-line fix in the scratch worktree only. Not committed, not fixed on main.
- Merge map row 12's deletion list omits `adapters/mujoco.py` (uses `fea.joint_loads`), `opencae_cli.py` (imports `fea`), and `sim.py` (holds the joint loads). These must stay or move before fea.py shrinks.
