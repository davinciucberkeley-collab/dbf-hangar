# Brief T167-es3054hv-orientation: ES3054HV library mesh and frames, shaft on the 28.4 x 13 face (estimate)

class: hard · role: builder-plus · plan: standardization, ledger T167 (follows T165, D127) · rules: designs/ and core/ never in one commit

Why hard: one library part feeds a design whose linkages, interference rows and baseline depend on its frames, and no measurement exists. The result is an estimate, labelled as such, and design rows move.

## Environment
- Windows 11 + Git Bash. Use absolute paths only (e.g. `C:/Users/trist/wt/t167-es3054hv/...`); never `../` or `~`: they resolve from the wrong folder inside a worktree.
- Worktree: `git -C C:/Users/trist/dbf-hangar worktree add C:/Users/trist/wt/t167-es3054hv -b std/t167-es3054hv main`; work only there; create nothing outside `C:/Users/trist/wt/t167-es3054hv`.
- Venv per worktree: `python -m venv C:/Users/trist/wt/t167-es3054hv/.venv`, then `cd C:/Users/trist/wt/t167-es3054hv && C:/Users/trist/wt/t167-es3054hv/.venv/Scripts/python.exe -m pip install -e ".[mcp,dev]"`; use that python for every command.
- Venv via uv when `uv` is on PATH: `cd C:/Users/trist/wt/t167-es3054hv && uv venv`, then `uv pip install -e ".[mcp,dev]"`. Plain pip (above) is the fallback.
- CI status: use the GitHub CLI by full path, with the repo given explicitly: `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run list --branch std/t167-es3054hv --limit 1` and `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run view <id> --json headSha,jobs -q '.headSha, (.jobs[]|.name+" "+.conclusion)'` (`--log-failed` on failure). Never poll api.github.com with unauthenticated curl.
- Brief paths in launch prompts are repo-relative (`plans/<plan>/briefs/<name>.md`).
- `.gitattributes` forces LF (`* text=auto eol=lf`); do not change line endings. After your commit, `git ls-files --eol | grep -c "w/crlf"` must print `0`.
- Edit only the files the brief lists. No repo-wide `sed` or search-and-replace; nothing "while you are there".
- Tests: run targeted tests locally (the files the change touches). CI is the one full run (`pytest -q -n auto -m ""` in `validate.yml`); reviewers judge CI by `headSha`, not by a local full run.
- Logs only under `C:/Users/trist/wt/t167-es3054hv/.logs/`; no other log location.
- Push only the branch named in the brief and wait for CI; never push or merge `main`.
- Never run Python through stdin; write scripts to files under `.logs/` (not committed). Never edit the plan file, `PROGRESS.md`, `ledger/`, `reviews/`.

## Premise correction (checked against main 4012023)
The part `emax-es3054hv-servo` is NOT used by `c172-rc`, nor by `tests/fixtures/c172-rc-frozen` or `tests/fixtures/c172-rc-linkage-frozen` (`git grep emax-es3054hv-servo` hits only: `knowledge/parts/emax-es3054hv-servo/part.yaml`, `designs/concept-a` (BOM `library_part` only, geometry from its own `meshes/`), and `designs/concept-a-test-refactor` (`mec-001-r`, `mec-001-l` with `generator: library_part`, plus BOM line 2404)). So NO c172 pin or baseline is expected to move; if one does, that is a defect: stop. The pins and baselines expected to move are those of `concept-a-test-refactor` only (see Expected movement).

## Where
Branch `std/t167-es3054hv`; worktree `C:/Users/trist/wt/t167-es3054hv`. Two commits, in this order:
1. Library commit (no `designs/`, no `core/`): `knowledge/parts/emax-es3054hv-servo/mesh.stl`, `knowledge/parts/emax-es3054hv-servo/part.yaml`, `tests/test_parts_meshes_centred.py` (only if it asserts this part; it does not today: grep shows no es3054 there, so leave it), new `tests/test_es3054hv_orientation.py`.
2. Design commit (no `core/`): message says it re-centres the `concept-a-test-refactor` baseline for the library change. Files: `designs/concept-a-test-refactor/baseline.json` and, only if `plane` writes it, `designs/concept-a-test-refactor/CHANGELOG.yaml`; via `plane baseline update` only, never hand edits. If its linkage rows stop meeting their `expect`, see Stop rule.
Not allowed: `core/`, `standards/`, `schema/`, `ledger/`, `reviews/`, `plans/`, `PROGRESS.md`, `designs/concept-a/`, `designs/concept-a-param/`, `designs/c172-rc/`, any other design, `tests/fixtures/` (stop if a fixture needs a change).

## Known failures
none expected. Check before starting: `plane baseline check designs/concept-a-test-refactor` exits 0 on main; save its output to `.logs/before.txt`.

## Plan coverage
| Item | Status |
|---|---|
| Mesh and frames replaced together, shaft out of the 28.4 x 13 face | covered |
| Real measurement of a unit (caliper) | deferred (no data; stays "estimate", the part keeps `cad_status: representative-envelope`) |
| Fill the servo into a solid box (D127 left it out) | covered by default (see Decision), because the ledger asks for a replacement mesh, not an envelope fix; the old non-box mesh is a union of a box and a spline stub |

## Decision with default (the conductor may override before launch)
Default: rebuild the mesh as union of (A) a box 28.4 (x) x 13.0 (y) x 26.7 (z) and (B) the existing spline stub (4.0 x 4.0 mm square cross-section, 3.92 mm tall, as in the current mesh), so the shaft exits the 28.4 x 13 face (normal +z) and the broad 28.4 x 26.7 faces are the sides. Real servos have this shape (shaft on the small top face). If the conductor wants rotation instead of a rebuild: a rigid rotation cannot move the stub from the 13 mm axis to the 26.7 mm axis, so a rebuild is the only way; do not rotate.

## Exact steps and outputs
1. Tests first, new `tests/test_es3054hv_orientation.py` (see them fail on today's mesh):
   a. `test_servo_body_is_28_4_x_13_x_26_7`: load `knowledge/parts/emax-es3054hv-servo/mesh.stl` with trimesh; the body extent: take vertices with z below the box top (`z <= box_top_z + 1e-6`, `box_top_z` = the output frame z minus the stub height 3.92 mm... use the part.yaml `mount_face.point[2]`) and assert their bounding box extents are `(28.4, 13.0, 26.7)` within 0.01.
   b. `test_shaft_exits_small_face`: the frames `output.axis` is `[0, 0, 1]`; the stub's bounding box (vertices above `mount_face.point[2]`) has extents `(4.0, 4.0, 3.92)` within 0.01 and its centre xy equals `output.point[:2]` within 0.01.
   c. `test_mesh_is_watertight_and_centred`: `mesh.is_watertight` True; the bounding-box centre of the whole mesh is `(0, 0, 0)` within 0.01 (the convention in `tests/test_parts_meshes_centred.py`); the volume is within 1 % of `28.4*13.0*26.7 + 4.0*4.0*3.92`.
   d. `test_part_yaml_matches_mesh`: `dimensions_mm` equals the whole-mesh bounding-box extents rounded to 0.1 (list of 3 floats, x y z); `mount_face.point` and `output.point` lie on/at the mesh: `mount_face.point[2]` equals the box top z, `output.point[2]` equals the stub top z.
2. Generate the mesh with a file script `.logs/mkservo.py` (not committed): `trimesh.creation.box(extents=(28.4, 13.0, 26.7))` plus `trimesh.creation.box(extents=(4.0, 4.0, 3.92))` translated to x = -10.7, y = 0, z = 13.35 + 1.96; union with `trimesh.boolean.union(..., engine="manifold")`; then translate so the bounding-box centre is the origin (z shift = -(total height)/2 + ... compute from the bounds, do not hand-derive); write binary STL to `knowledge/parts/emax-es3054hv-servo/mesh.stl`. Print the box top z and stub top z AFTER centring; these are the numbers for step 3.
3. `knowledge/parts/emax-es3054hv-servo/part.yaml`: update exactly these keys and no others: `dimensions_mm` ([28.4, 13.0, 30.62] in x y z, the whole-mesh extents; check against the script output), `frames.output.point` (x -10.7, y 0, z = stub top z), `frames.mount_face.point` (x 0, y 0, z = box top z), `frames.mount_face.normal` and `frames.output.axis` stay `[0, 0, 1]`, `ports.signal.point` (x 14.2, y 0, z = box top z minus 8.0; direction stays `[1, 0, 0]`), `cad_source` (append `; T167: mesh rebuilt as a 28.4 x 13 x 26.7 mm box with the spline on the 28.4 x 13 face (estimate, not measured)`), `frames_source` and `ports_source` (rewrite to say: estimate from the rebuilt mesh, shaft on the 28.4 x 13 face per the real servo, replace when measured). `mass_g` stays 20.5. Keep valid YAML (quote values containing `: `). Check: `.venv/Scripts/python.exe -m hangar.cli part validate emax-es3054hv-servo` if that command exists (grep `core/hangar/cli.py` for `part`), else `.venv/Scripts/python.exe -m pytest tests/test_parts_meshes_centred.py tests/test_library_parts.py -q -n 0` (use whichever of these files exist; list `tests/ | grep -i part`).
4. Run `tests/test_es3054hv_orientation.py` until all four pass. Commit 1 (library) now.
5. Re-centre `designs/concept-a-test-refactor`: run `plane design validate designs/concept-a-test-refactor --tier all --json` (save `.logs/after.json`) and compare with `.logs/before.txt`. The servo moved and grew in z, so T1.interference and T6 mechanism rows may change. Record every row that flips (id, old, new). If the only changes are interference/contact numbers on `mec-001-r`/`mec-001-l`, run `plane baseline update designs/concept-a-test-refactor` and commit it (commit 2), message body listing the flipped rows and the cause: "ES3054HV library mesh rebuilt (T167), servo body now 13 mm thick in y and 26.7 mm tall in z; frames follow".
6. If any T6 `mec-*-drive` row or any previously PASS row becomes FAIL: do NOT fix it by editing the design; stop (Stop rule).

## Expected movement (the builder re-centres these and states the cause in the commit)
| What | Moves? | Cause |
|---|---|---|
| `designs/concept-a-test-refactor/baseline.json` | yes (interference / mass-property rows for mec-001-r, mec-001-l; servo volume and bbox change) | library mesh rebuilt, T167 |
| `designs/concept-a-test-refactor` linkage rows (`T6.mechanism.*`) | possible | frames follow the mesh |
| `tests/fixtures/c172-rc-frozen`, `tests/fixtures/c172-rc-linkage-frozen`, `designs/c172-rc/baseline.json` | NO | part is not used there; any movement is a defect, stop |
| `designs/concept-a`, `designs/concept-a-param`, `designs/concept-a-reborn` baselines | NO | geometry from their own meshes or no use of the library mesh; if `baseline check` shows a change, stop |
| export hash of every design other than concept-a-test-refactor | NO | same reason |

## Pass check
```
cd C:/Users/trist/wt/t167-es3054hv
.venv/Scripts/python.exe -m pytest tests/test_es3054hv_orientation.py tests/test_parts_meshes_centred.py -q -n 0
.venv/Scripts/python.exe -m hangar.cli baseline check --all --format md      # 0 regressions, every design incl. concept-a-test-refactor after commit 2
git diff --stat main -- designs core standards schema tests/fixtures         # only concept-a-test-refactor baseline.json / CHANGELOG.yaml
```
Also: `plane export` of `designs/c172-rc`, `designs/concept-a-param` STL hashes identical before and after (script as in brief T182 step 0, hashes before from main).

## Commit
Two commits as above, trailers on both (agent attribution line, then `Co-authored-by: Tristan Hottier <185231225+TristanHottier@users.noreply.github.com>`). Push `std/t167-es3054hv`, wait for CI, report headSha, the list of flipped rows and the estimate caveat.

## Stop rule
Any c172 pin, fixture or baseline moves; any other design's baseline moves; a previously PASS T6 or interference row becomes FAIL on concept-a-test-refactor; `part validate` or the parts tests reject the new part.yaml; the numbers in step 3 disagree with the script output. Report the rows and numbers; do not edit the design to compensate (that needs a conductor decision, since D127 already held the servo back for the same reason: a filled servo adds 4 FAIL rows to concept-a-test-refactor).
