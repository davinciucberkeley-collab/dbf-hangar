# Brief D127-filled-envelopes: six library meshes rebuilt as filled boxes (W34-T14, D127)

class: easy · role: builder · plan: standardization · ledger: new task (conductor opens it) · decision D127 (last step: library rx/battery meshes become filled envelopes) · data-only: touches `knowledge/parts/` and one test file; no `core/`, no `designs/`.

Environment: `plans/2026-11-20-standardization/briefs/U16.1-env.md` with every `u16.1-SLUG` replaced by `d127-filled-envelopes`: worktree `C:/Users/trist/wt/d127-filled-envelopes`, branch `std/d127-filled-envelopes` (from main). Python: `<worktree>/.venv` if present, else `C:/Users/trist/dbf-hangar/.venv/Scripts/python.exe` with `PYTHONPATH=<worktree>/core`. Never `python -` with stdin.

## What is wrong today
Seven library parts have `cad_status: representative-envelope` and `generator: mesh_file`. None is a filled box (volume / box from dimensions_mm): rp3 receiver 18 % (centre of mass 20 mm off along x, outside the material), kakute 19 %, ms4525 45 %, speedybee ESC 48 %, tbs-m10q 64 %, tattu battery 74 %, emax-es3054hv servo 77 %. Joint-contact points, `design seat` and contact checks see these odd shapes. The other 22 envelope parts have no mesh (generated or point) and are not touched.

## Scope (decided by measurement, see Evidence)
Rebuild these SIX meshes as one filled box each, `trimesh.creation.box(extents=dimensions_mm)`, centred on the origin (same frame as now: bbox centre = origin, axes unchanged), binary STL, same file name `mesh.stl`:
`radiomaster-rp3-v2-elrs-rx`, `tattu-2300mah-4s-75c`, `holybro-kakute-f405-wing-mini`, `rmrc-ms4525-airspeed-pitot`, `speedybee-bls-35a-mini-v2-esc`, `tbs-m10q-gps-qmc5883`.
DO NOT touch `emax-es3054hv-servo` (filling it adds 4 new FAIL rows to concept-a-test-refactor: `T1.interference` clipping of mec-001-r/l with the pushrods, `T6.mechanism.mec-r-drive` and `mec-l-drive` collisions at -15 deg, and drops two PASS rows; that is a conductor decision, not this brief).
Mass stays: `mass_g` is explicit in every part.yaml and in every component; do not edit it. No part.yaml field changes except `cad_source` (below). Ports, frames, dimensions_mm, generator and params stay as they are.

## Files allowed
- The six `knowledge/parts/<id>/mesh.stl` (overwrite).
- The six `knowledge/parts/<id>/part.yaml`: append to the end of the existing `cad_source` string, nothing else: `; D127: mesh regenerated as a filled box from dimensions_mm (the imported shape was <N> % of its box)` with N = 18, 19, 45, 48, 64, 74 in the order of the id list above. Keep the existing text, including `lead stub removed` in tattu. Keep YAML quoting valid (tattu is single-quoted already; for the others wrap the whole value in double quotes if it now contains `: ` or `;`, and run the load check below).
- `tests/test_parts_meshes_centred.py`: change only the two tattu volume asserts (lines 55 and 74): `106353` / `106353 * 1e-3` become the box volume `37.0 * 106.7 * 36.2` (= 142914.1) with the same relative tolerance `1e-3`, i.e. `abs(m.volume - V) <= V * 1e-3` with `V = 37.0 * 106.7 * 36.2` written as a module constant `TATTU_BOX_MM3` at the top. Nothing else in that file.
Nothing else. No `designs/`, no `core/`, no `ledger/`, no `reviews/`, no `PROGRESS.md`, no `baseline.json`.

## Step 1: generate (scratch script outside the repo, e.g. `C:/Users/trist/AppData/Local/Temp/d127_mkbox.py`, run as a file)
```
import sys, pathlib, trimesh, yaml
root = pathlib.Path(sys.argv[1]) / "knowledge" / "parts"
for pid in sys.argv[2:]:
    d = yaml.safe_load((root / pid / "part.yaml").read_text(encoding="utf-8"))
    b = trimesh.creation.box(extents=d["dimensions_mm"])
    b.export(root / pid / "mesh.stl")
    print(pid, round(b.volume, 1), b.is_watertight)
```
Run: `python d127_mkbox.py <worktree> radiomaster-rp3-v2-elrs-rx tattu-2300mah-4s-75c holybro-kakute-f405-wing-mini rmrc-ms4525-airspeed-pitot speedybee-bls-35a-mini-v2-esc tbs-m10q-gps-qmc5883`.
Expected output (volume, watertight True for all):
`radiomaster-rp3-v2-elrs-rx 3749.2 True`, `tattu-2300mah-4s-75c 142914.0 True`, `holybro-kakute-f405-wing-mini 16050.0 True`, `rmrc-ms4525-airspeed-pitot 2100.0 True`, `speedybee-bls-35a-mini-v2-esc 11760.0 True`, `tbs-m10q-gps-qmc5883 4812.5 True`.
`.gitattributes` marks `mesh.stl` as LFS; commit normally (`git add` runs the filter). If `git lfs` is missing, stop (stop rule).
Known and accepted: rp3 box is 72.1 mm long (dimensions_mm) vs the old 72.14; its port x = 36.07 sits 0.02 mm outside the new end face. Do not edit ports.

## Evidence (measured by the tactician on scratch copies of main 0f60730; the builder does not redo it)
Only designs whose COMPONENT geometry is `library_part` of these parts change: c172-rc (battery, receiver). concept-a, concept-a-param, concept-a-reborn, concept-a-test-refactor, c0-*, tiltwing-cakir, example-tailsitter-wing name these parts only in their BOM (`library_part:` rows) or not at all, so their geometry, GLB and rows do not change. There are no rehearsal designs in `designs/`.
c172-rc, before vs after (full `validate`, `mass`, `export glb`):
- T1 rows: identical (attachment_contact FAIL on `fuselage-servo-rud` 2.6 mm and interference FAIL `tail-fixed`/`servo-elev` 2 mm^3 are unchanged and unrelated; `fuselage-battery` and `fuselage-receiver` tape joints stay OK; no floating row appears). Same 90 distinct (check, status) keys.
- Rows whose text changes by digits only (baseline keys mask numbers, so `designs/c172-rc/baseline.json` does NOT change): T3.static_margin 10.5 % -> 10.6 % MAC; T3.trim tail lift 0.24 -> 0.23 N; T2.sim_drop_loads SKIP text elevator carries 0.6 -> 0.5 N, rudder 0.4 -> 0.3 N.
- Mass 627.18 g unchanged (explicit mass_g). CG moves: whole aircraft [256.34, -0.40, -25.92] -> [256.16, -0.01, -24.41] mm; battery CG [290.77, -0.9, -43.99] -> [290.0, 0.0, -40.5]; receiver CG [174.94, 0.0, -51.71] -> [195.0, 0.0, -51.0] (the old receiver mesh centre was outside the material).
Export hashes: `export glb` of c172-rc CHANGES (sha256 b9e2654b... -> 7f34af45...); every other design's GLB is byte-identical (checked concept-a d8c747d5...; the others hold by the rule above). Hashes are Windows scratch values; do not pin them anywhere, compare only before/after on the same machine.
Library tests: `tests/test_parts_meshes_centred.py::test_tattu_numbers` and `::test_library_loader_still_builds_it` fail on the old volume 106353 (fixed by the allowed edit); `test_every_meshed_part_is_one_body_centred_on_its_envelope`, `tests/test_wires.py`, `tests/test_lazy_mass.py` pass unchanged (24 passed).

## Pass check (run in this order, all must hold)
1. Load check, one line each, expected `OK`: `python -c "import sys; sys.path.insert(0,'core'); from hangar.geom import library; [library.load_part(p) for p in library.list_parts()]; print('OK')"` (run from the worktree).
2. `pytest -q -m "" tests/test_parts_meshes_centred.py tests/test_wires.py tests/test_lazy_mass.py` -> all pass.
3. `pytest -q -m "" tests/test_generated_tails.py tests/test_four_bar.py tests/test_derived_hinge.py tests/test_baseline.py` -> all pass (each is slow, up to 5 min; run one file per command). Any failure here: stop rule.
4. Same-machine before/after on c172-rc and concept-a-test-refactor (main checkout = before, worktree = after): `plane export designs/<d> --format glb --out <file>` then sha256: c172-rc differs, concept-a-test-refactor is identical.
5. `plane baseline check designs/c172-rc designs/concept-a-test-refactor designs/concept-a` (from the worktree) -> no new failures, exit 0. (Slow; background is not allowed, run in the foreground in separate commands.)
6. `git diff --stat main` lists exactly: 6 mesh.stl, 6 part.yaml, 1 test file. `git diff main -- designs core` is empty.
7. Commit message `library: six envelope meshes rebuilt as filled boxes (W34-T14, D127)`, blank line, `Base: main`, blank line, trailers. Push `std/d127-filled-envelopes`; wait for CI; report `headSha`.

## Stop rule
Stop and report to the conductor, changing nothing further, if: any step-1 volume differs from the expected list; a part.yaml fails the load check after the edit; any test in steps 2-3 fails other than the two tattu asserts you were told to edit; the c172-rc baseline check reports a new failure; the concept-a-test-refactor GLB hash changes; `git lfs` fails; or the diff needs any file outside "Files allowed". Do not fix, tune thresholds, edit designs or rewrite ports to make a check pass.
