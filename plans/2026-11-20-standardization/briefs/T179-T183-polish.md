# Brief T179-T183-polish: design seat docs and strip width; T181/T180 review nits

class: easy · role: builder · plan: standardization, ledger T179 + T183 · rules: no design data, no thresholds

## Environment
- Windows 11 + Git Bash. Use absolute paths only (e.g. `C:/Users/trist/wt/t179-t183-polish/...`); never `../` or `~`: they resolve from the wrong folder inside a worktree.
- Worktree: `git -C C:/Users/trist/dbf-hangar worktree add C:/Users/trist/wt/t179-t183-polish -b std/t179-t183-polish main`; work only there; create nothing outside `C:/Users/trist/wt/t179-t183-polish`.
- Venv per worktree: `python -m venv C:/Users/trist/wt/t179-t183-polish/.venv`, then `cd C:/Users/trist/wt/t179-t183-polish && C:/Users/trist/wt/t179-t183-polish/.venv/Scripts/python.exe -m pip install -e ".[mcp,dev]"`; use that python for every command.
- Venv via uv when `uv` is on PATH: `cd C:/Users/trist/wt/t179-t183-polish && uv venv`, then `uv pip install -e ".[mcp,dev]"`. Plain pip (above) is the fallback.
- CI status: use the GitHub CLI by full path, with the repo given explicitly: `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run list --branch std/t179-t183-polish --limit 1` and `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run view <id> --json headSha,jobs -q '.headSha, (.jobs[]|.name+" "+.conclusion)'` (`--log-failed` on failure). Never poll api.github.com with unauthenticated curl.
- Brief paths in launch prompts are repo-relative (`plans/<plan>/briefs/<name>.md`).
- `.gitattributes` forces LF (`* text=auto eol=lf`); do not change line endings. After your commit, `git ls-files --eol | grep -c "w/crlf"` must print `0`.
- Edit only the files the brief lists. No repo-wide `sed` or search-and-replace; nothing "while you are there".
- Tests: run targeted tests locally (the files the change touches). CI is the one full run (`pytest -q -n auto -m ""` in `validate.yml`); reviewers judge CI by `headSha`, not by a local full run.
- Logs only under `C:/Users/trist/wt/t179-t183-polish/.logs/`; no other log location.
- Push only the branch named in the brief and wait for CI; never push or merge `main`.
- Never run Python through stdin; write scripts to files under `.logs/` (not committed). Never edit the plan file, `PROGRESS.md`, `ledger/`, `reviews/`.

## Where
Branch `std/t179-t183-polish`; worktree `C:/Users/trist/wt/t179-t183-polish`. Files allowed (only these):
`core/hangar/ops/bay.py`, `core/hangar/design.py`, `core/hangar/studio.py`, `core/hangar/cli.py` (one hunk in `build_index_cmd`, step 4, only if the tag is not set in `core/hangar/index.py`), `core/hangar/index.py` (step 4 alternative), `core/hangar/checks.py` (one line), `viewer/app.js`, `docs/cli.md` (regenerated, never by hand), `tests/test_design_seat.py`, `tests/test_archived_designs.py`, `tests/test_build_index_design.py`. If another file seems needed: stop.
Not allowed: `designs/`, `standards/`, `schema/`, `ledger/`, `reviews/`, `plans/`, `PROGRESS.md`.

## Known failures
none.

## Plan coverage
| Item | Status |
|---|---|
| T179a: document strip / footprint gap / cg offset in the `design.seat` op summary, regenerate docs/cli.md | covered (step 1) |
| T179b: strip width along the contact-patch principal axes (minimum hull width) | covered (step 2) |
| T183a: Studio imports private `_is_archived` | covered (step 3) |
| T183b: build-index --archived entries lack `archived: true` | covered (step 4) |
| T183c: viewer reload() fallback can pick an archived design | covered (step 5) |
| T183d: test_baseline_check_all_skips_archived takes 426 s | covered (step 6) |
| T183e: checks.py:525 `label =a.get` spacing | covered (step 7) |
| team-guide bullet for design seat | dropped (not in ledger T179 text; docs/team-guide.md is outside the file list) |

## Exact steps and outputs
For steps 2, 4, 5, 6 write the test first, run it, see it fail (step 6: see it pass fast), then make the change.

1. `core/hangar/ops/bay.py` line 300, `@op(name="design.seat", summary=...)`: append to the end of the summary string, after "refuses when the part has no host surface in that direction.", exactly:
   ` The data and the WARN give the support strip width (narrow side of the contact patch, normal to --dir), the CG distance outside the patch (cg_offset) and the largest gap between the part's bottom and the host under it (footprint_gap: the shim or tray height).`
   Regenerate: `cd C:/Users/trist/wt/t179-t183-polish && .venv/Scripts/python.exe -m hangar.cli docs cli --out docs/cli.md`. `git diff --stat docs/cli.md` must show only the design seat paragraph changed.

2. Strip width, `_support_geometry` in `core/hangar/ops/bay.py` (line ~277). Today `strip = min(max(q[i] for q in pts) - min(q[i] for q in pts) for i in (0, 1))` is axis-aligned in the (u, v) basis, so a diagonal strip reads too wide. Replace it with the minimum width of the convex hull of `pts`: compute `hull = _hull(pts)` first (move that existing line above the strip line); if `len(hull) < 3` strip is `0.0`; else for each hull edge (a, b) take the unit normal n = (-(b1-a1), b0-a0)/|b-a| (skip zero-length edges), width_e = max(p . n) - min(p . n) over all hull points p, and strip = min over edges (as a Python float). The early return for no support points (`return False, None, 0.0`) stays unchanged. Change nothing else in the function.
   Test first, in `tests/test_design_seat.py`, new `test_strip_is_minimum_hull_width`: `from hangar.ops.bay import _support_geometry`; `meshes = [trimesh.creation.box((10, 10, 10))]`, `d = np.array([0.0, 0.0, -1.0])`.
   - `support = np.array([[0,0,0],[10,10,0],[1,0,0],[11,10,0]], float)` (diagonal strip, hull width 1/sqrt(2)): assert third return value `== pytest.approx(0.7071, abs=0.01)`.
   - `support = np.array([[0,0,0],[20,0,0],[0,4,0],[20,4,0]], float)`: assert `== pytest.approx(4.0, abs=0.01)`.
   (Import `trimesh`, `numpy as np`, `pytest` if the file lacks them.) The first assert fails on the old code. Existing `test_cg_warning_is_actionable` (`3.5 <= strip_mm <= 5.01`) must stay green unchanged.

3. `core/hangar/design.py`: rename `_is_archived` to `is_archived` (def line ~251, uses ~262 and ~266). `core/hangar/studio.py` lines 30 and 90: import and call `is_archived`. Then `git grep -n "_is_archived" -- core tests viewer docs` must print nothing. If a file outside the allowed list uses it: stop.

4. `plane build-index --archived`: each index entry for an archived design must carry `"archived": true`; entries of non-archived designs must not get the key. Implement in `build_index_cmd` (`core/hangar/cli.py` ~line 210; the archived ids are `{p.parent.name for p in archived_designs()}`) or in `core/hangar/index.py` `design_entry`, one small hunk. Test first in `tests/test_build_index_design.py`, new `test_build_index_archived_entries_are_tagged`: copy the pattern of the existing `--archived` test in that file (same fast build setup; run no extra heavy builds); assert each entry whose id is archived has `entry.get("archived") is True`, and every other entry lacks the key `"archived"`.

5. `viewer/app.js`, `reload()` (~line 271): replace `state.index.designs[0]?.id ?? null` with `visible()[0]?.id ?? null`. Test first in `tests/test_archived_designs.py`, new `test_viewer_reload_falls_back_to_visible`: read `viewer/app.js` as text (same way the existing viewer string test in that file does); take the slice from `async function reload` to `window.planeViewer`; assert `"state.index.designs[0]" not in slice` and `"visible()[0]" in slice`.

6. `tests/test_archived_designs.py` `test_baseline_check_all_skips_archived` (line 33): add `monkeypatch` to its signature and `monkeypatch.setattr(cli, "_designs", lambda paths, all_designs: [])` before the `invoke`; keep the four existing asserts unchanged (the `archived, skipped` lines come from `archived_designs()`). If the exit code is then not 0, stop and report (do not build a fake report). Run `.venv/Scripts/python.exe -m pytest tests/test_archived_designs.py::test_baseline_check_all_skips_archived -q -n 0 --durations=1` and paste the time: it must be under 10 s. Do not add a `slow` marker.

7. `core/hangar/checks.py` line 525: `label =a.get(` becomes `label = a.get(`. Nothing else in that file.

## Pass check
```
cd C:/Users/trist/wt/t179-t183-polish
.venv/Scripts/python.exe -m pytest tests/test_design_seat.py tests/test_archived_designs.py tests/test_build_index_design.py tests/test_cli_doc.py tests/test_ops_contract.py -q -n 0
```
all pass (`test_cli_doc.py` proves docs/cli.md is current). `git grep -n "_is_archived" -- core tests viewer docs` and `git grep -n "label =a" -- core` print nothing. `git diff --stat` lists only allowed files; `git diff --stat -- designs schema standards ledger reviews plans PROGRESS.md` is empty. No design is touched, so export hashes and baselines cannot move.

## Commit
One commit on `std/t179-t183-polish`, message `T179+T183: design seat docs and hull-width strip; archive review nits`, then the trailers (agent attribution line, then `Co-authored-by: Tristan Hottier <185231225+TristanHottier@users.noreply.github.com>`). Push the branch, wait for CI, report headSha.

## Stop rule
A test needs a file outside the list; step 6 exit code is not 0; docs/cli.md changes outside the design seat paragraph; any existing seat test fails after step 2 (report old and new strip numbers). Report the blocker; do not improvise.
