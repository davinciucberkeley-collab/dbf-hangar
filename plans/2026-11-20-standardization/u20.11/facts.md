# U20.11 facts (scout W35-S3), tickets T184, T188

Run date: 2026-12-08 (local clock 02:14 to 02:21 for validate runs). Repo: C:/Users/trist/dbf-hangar, branch main, not committed.
Envs: A = C:/ProgramData/miniforge3/python.exe (Python 3.13.13). B = C:/Users/trist/dbf-hangar/.venv/Scripts/python.exe (Python 3.13.13).
Scratch outputs: C:/Users/trist/AppData/Local/Temp/claude/56ffcdcd7ae967f7/44b963d0-55e7-40b4-ab48-7fb9b502ef73/scratchpad/ (val_*.json, cmp_t1.py, pairs.py, run_validate.sh, ci_*.log)

## 1. Local package versions

Command (run per env, from C:/Users/trist/dbf-hangar, PYTHONPATH=C:/Users/trist/dbf-hangar/core):
`python -c "import importlib.metadata as m; [print(p, m.version(p)) for p in ['mujoco','trimesh','manifold3d','numpy','scipy','rtree']]"`

Env A output:
```
mujoco 4.0.1
trimesh 5.2.1
manifold3d 3.5.5
numpy 2.5.3
scipy 1.18.1
rtree 1.4.1
```
Env B output:
```
mujoco 4.0.1
trimesh 5.2.1
manifold3d 3.5.5
numpy 2.5.5
scipy 1.18.1
rtree 1.4.1
```
Distribution paths (`sys.prefix` and `m.distribution(...)._path`): A loads from C:\ProgramData\miniforge3 and C:\Users\trist\AppData\Roaming\Python\Python313\site-packages (user site). B loads from C:\Users\trist\dbf-hangar\.venv\Lib\site-packages. B has no pip module (`No module named pip`).

Note: env B does NOT have mujoco 4.1.0 or trimesh 5.2.2, which ledger T188 attributes to "a fresh venv". The T188 "fresh venv" was not found locally. Nothing was installed.

## 2. What CI installs

Command: `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run view <id> --log > ci_<id>.log`, then grep "Successfully installed".
Runs used (from `gh run list --workflow validate`):
- 48024183406, headBranch main, event push, conclusion success, created 2026-12-08T08:55:19Z.
- 48034917315, headBranch std/integration-w35-9, event push, conclusion success, created 2026-12-08T09:58:51Z.

Install line is `pip install -e ".[mcp,dev,aero]"` (validate.yml, validate and baseline jobs) and `pip install pyyaml` (scope job).
Command: `grep "Successfully installed" ci_<id>.log | grep -o -E "(mujoco|trimesh|manifold3d|numpy|scipy|rtree)-[0-9][^ ]*" | sort | uniq -c`

Output for both runs (identical, 8 occurrences each, one per job):
```
8 manifold3d-3.5.5
8 mujoco-4.1.0
8 numpy-2.5.5
8 rtree-1.4.1
8 scipy-1.18.1
8 trimesh-5.2.2
```
Runner OS: ubuntu-latest and windows-latest (validate.yml matrix). Python 3.12 in CI (validate.yml setup-python "3.12").

Comparison with local: CI has mujoco 4.1.0 and trimesh 5.2.2 (local A and B both have 4.0.1 and 5.2.1). manifold3d 3.5.5, scipy 1.18.1, rtree 1.4.1 match. numpy 2.5.5 matches B only.

## 3. Validate runs on designs/c172-rc

Command: `PYTHONPATH=C:/Users/trist/dbf-hangar/core [PLANE_CAD_OVERLAY=off] <python> -m hangar.cli validate designs/c172-rc --format json --out <scratch>/val_<run>.json`
- "off" runs set PLANE_CAD_OVERLAY=off. "default" runs leave it unset. Overlay root resolution (core/hangar/geom/overlay.py lines 31-43): unset env and no config file falls back to Path.home()/parts-cad, which is C:/Users/trist/parts-cad on this machine. The local overlay was used only through the overlay, not copied.

Exit codes and wall time (from timings.txt):
```
A_off rc=1 secs=89
A_default rc=1 secs=141
B_off rc=1 secs=79
B_default rc=1 secs=139
```
None exceeded 10 minutes. rc=1 in all runs: report has accepted=false.

Counts (`json.load` script cmp_t1.py, run with env A):
```
A_off      accepted= False max_tier= 9 tier1= SKIP T1 rows= 105 FAIL= 0
A_default  accepted= False max_tier= 9 tier1= FAIL T1 rows= 105 FAIL= 2
B_off      accepted= False max_tier= 9 tier1= SKIP T1 rows= 105 FAIL= 0
B_default  accepted= False max_tier= 9 tier1= FAIL T1 rows= 105 FAIL= 2
```
Total FAIL rows: A_off 17 (tier 8 only), A_default 19 (tiers 1 and 8), B_off 17 (tier 8), B_default 19 (tiers 1 and 8).
Tier 1 status (tier-level field) is SKIP with overlay off and FAIL with overlay on; the JSON gives no message for the tier status, so the reason for SKIP was not determined. The T1 FAIL rows appear only with the overlay on. The T1 FAIL count of 0 with overlay off matches ledger T184.

Rows that differ (A_off = B_off and A_default = B_default; overlay is the only variable that changes rows):

| check_id | overlay off (A and B) | overlay default (A and B) |
|---|---|---|
| T1.attachment (fuselage-servo-rud) | PASS, "fuselage-servo-rud: glued joint OK" (data {}) | row absent (the contact FAIL path skips it with `continue`) |
| T1.attachment_contact | no row | FAIL, "fuselage-servo-rud: parts are 2.6 mm apart (tolerance 2.0 mm)", data {"gap_mm": 2.6, "joint": "fuselage-servo-rud"} |
| T1.interference | PASS, "no clipping between unattached parts" | FAIL, "clipping: tail-fixed and servo-elev overlap 2 mm^3", data {"pair": ["tail-fixed", "servo-elev"], "volume_mm3": 2.4} |

T1.attachment row counts: 39 with overlay off, 38 with overlay on (the difference is the fuselage-servo-rud row). All other T1 rows (T1.kinematic_link SKIPs, T1.motor_has_prop, etc.) are identical between overlay off and default, and between A and B. Full-precision comparison of A_default and B_default data showed no differences in these rows.

## 4. First divergent numbers and the library calls

Reproduction script: scratchpad/pairs.py, run with `PYTHONPATH=C:/Users/trist/dbf-hangar/core [PLANE_CAD_OVERLAY=off] <python> pairs.py`. It calls the same functions the gate uses (checks._min_distance, checks._overlap_volume) on the same meshes (component_parts from designs/c172-rc/plane.yaml).

Output env A and env B (same numbers in both; only numpy differs and it does not change these values):
```
overlay=off:
  attachment fuselage -> servo-rud, method glued, embed_ok True
  gap fuselage servo-rud 1.6435609741413229
  overlap fuselage servo-rud 0.0
  overlap tail-fixed servo-elev 0.0
overlay=default:
  attachment fuselage -> servo-rud, method glued, embed_ok True
  gap fuselage servo-rud 2.6037295528465947
  overlap fuselage servo-rud 0.0
  overlap tail-fixed servo-elev 2.3668647270360004
```
Divergent numbers:
- T1.attachment_contact (fuselage-servo-rud): gap 1.644 mm with overlay off (under the 2.0 mm tolerance, so PASS) vs 2.604 mm with overlay on (FAIL). Validate rounds this to 2.6 mm.
- T1.interference (tail-fixed vs servo-elev): overlap 0.0 mm^3 with overlay off vs 2.367 mm^3 with overlay on. Validate reports 2.4 in data (1 decimal) and "2 mm^3" in the message. Threshold: interference_max_mm3 = 1.0 (standards/design-standards.yaml line 17). The clash is reported when v > 1.0.
- Threshold for the contact row: attach_tolerance_mm = 2.0 (standards/design-standards.yaml line 13).

Library calls (core/hangar/checks.py):
- Gap (T1.attachment_contact): `_min_distance` at lines 277-291. Uses `trimesh.sample.sample_surface(pa, 400, seed=1)` (lines 281-282) and `trimesh.proximity.signed_distance` (lines 285, 288). Called via `_PairCache.gap` (lines 73-81, call at line 78) from `_contact_and_clash_checks` at line 540 (`d = cache.gap(meshes, tf, p, c, tol)`), compared at line 541 (`if d > tol`), FAIL row at lines 542-544.
- Overlap volume (T1.attachment_overlap decision line 538 and T1.interference line 627): `_overlap_volume` at lines 261-274. Exact boolean is `trimesh.boolean.intersection([pa, pb], engine="manifold")` at line 270 (manifold3d). Bounding-box prefilter at lines 266-268. Fallback to bbox product on exception (lines 271-272).
- Interference FAIL row: lines 633-634. PASS row: lines 636-637.
- Mujoco is not imported or called in the tier-1 geometry path: `grep -n mujoco core/hangar/checks.py` returns no lines. mujoco appears only in core/hangar/adapters/mujoco.py, core/hangar/sim.py, core/hangar/ops/sim.py, core/hangar/baseline.py, core/hangar/adapters/__init__.py.
- The T1.attachment_contact and T1.interference rows are not produced in core/hangar/gates/*.py. The gate directory only has describe.yaml entries at lines 52 and 76. ops/gates.py line 19 maps T1.attachment_contact to the standard key.

Libraries on the path for the divergent numbers: trimesh 5.2.1 (sample_surface, proximity.signed_distance, boolean.intersection) and manifold3d 3.5.5 (boolean engine). rtree 1.4.1 is used by trimesh proximity queries (inference, not opened in source here).

## 5. Changelog check (optional, cheap)

Opened: https://github.com/mikedh/trimesh/releases/tag/5.2.2 (checked 2026-12-08). Summary: 10 items (docstrings, zero vertex normals on thin triangles, GLTF attribute casting, meshio tempfile, slicing endpoints, PBR glossiness, byte dict keys, Trimesh.subdivide with 1D vertex attributes, alpha cleanup). None mention boolean, manifold, proximity, signed_distance, sample or rtree. Tool result: no matching entries.

Opened: https://github.com/google-deepmind/mujoco/releases/tag/4.1.0 (checked 2026-12-08). Summary: CPU stepping about 1.4x faster; new mju_QP; tendon wrapping; breaking changes to cable springs, Filament defaults and solmix removal. Collision/contact changes: capsule-box and capsule-2D-flex contact misses fixed; plane-capsule frame fixed; passive flex contacts use friction. Tier-1 code does not call mujoco (see section 4).

Not verified: trimesh 5.2.1 vs 5.2.2 numerical change in the two numbers above. The needed test (run validate with trimesh 5.2.2 and mujoco 4.1.0) requires an install, which was not done.

## Likely cause (inference, not verified)
The T1 FAIL rows come from the overlay servo meshes sitting 0.6 mm further from the fuselage mount and 2.4 mm^3 into tail-fixed, not from the library version: both local envs have the same library versions and produce identical FAIL rows. CI reported trimesh 5.2.2 and mujoco 4.1.0, but CI was not shown to run with the overlay, so the T188 version hypothesis is untested here.

## Pass check
- Every claim above has its command or source (sections 1 to 5). No file outside plans/2026-11-20-standardization/u20.11/ was written. Scratch files are in the scratchpad.
- No install, pip, edit of designs/code/ledger, or commit was done.
- No CAD was copied from C:/Users/trist/parts-cad. Only the overlay was read through hangar.
- Stop-rule check: no `python -` stdin use. The `-I` flag was not used for env A because it hid user site-packages; A was run with PYTHONPATH only.
