# T180-set-before-cache: build each state's wing core once per `design set`

class: hard (builder-plus)
ledger: T180 (perf; source `plans/2026-11-20-standardization/u14.1/dry-run-2026-12-01.md`, row "Step 5, set"). Environment: `plans/2026-11-20-standardization/briefs/U16.1-env.md`, SLUG = `t180-set-cache`, `<unit>` = `t180-set-cache`, branch `std/t180-set-cache`, worktree `C:/Users/trist/wt/t180-set-cache`. Core + tests only: nothing under `designs/` may change.

## Problem (advisor 12-01, T180 note)
`design set` (`core/hangar/ops/edit.py:133`, also :211, `ops/batch.py:109`, `ops/bay.py:198`) calls `regeneration_report(old_text, new_text, plane)` (`core/hangar/geom/resolve.py:160`). It resolves the old and new design (`resolve_design_data` -> `fill_swept_poses` at resolve.py:96 -> `swept_cut_poses` in `geom/sweeps.py:12`; then `fill_generated_mass`), then `generated_volumes`, `_aircraft` (`mass_properties`) and `_interference` (`checks.interference_rows`) rebuild geometry for both states again. With U16.2 swept pockets, `kernel.difference` at `geom/wing.py:231` costs 14 to 15 s per wing core (was 0.5 s) and runs twice per set. A content cache `_BASE_PARTS` (`core/hangar/geometry.py:143 _base_parts`, key `_base_key`, cleared wholesale at `_BASE_PARTS_MAX`) exists but evidently does not stop the repeat; finding why is step 1.

## Goal
Within one `regeneration_report` call, every distinct (component content) is built once per state: the wing core builds once for the old state and once for the new state, no more. Outputs unchanged.

## Step 1: measure first (no code change yet)
Create `.logs/count_builds.py` (local, not committed) that monkeypatches `hangar.geom.wing`'s difference call site (`kernel.difference` as used in `wing.py`, wrap with a counter keyed by the component id/params hash) and calls `regeneration_report` on a scratch copy of `designs/concept-a-param` with `parameters.span_mm` 900 -> 940 (the demo dry-run set). Print builds per state. Run as a script file (`$PY .logs/count_builds.py`), never `python -` with stdin. Paste the counts in your report; they tell you which of these is the cause, and the fix targets that one:
 (i) `_BASE_PARTS` key differs between the resolve-time call and the later calls (e.g. `cut_poses` content or ordering, `_outline_component` stripping `cut_files`, or `_base_key` returns None for some param);
 (ii) `swept_cut_poses`/`_configurations` builds the wing inside `pose_transforms`/`Design` use;
 (iii) cache eviction (`_BASE_PARTS_MAX`) between old and new states;
 (iv) `_interference` or `mass_properties` calling `component_parts` on a dict that differs from the resolved one.
Fix the cause with the smallest change: pass the already-built meshes (or a per-call dict keyed by `_base_key(c, base)`) through `regeneration_report` -> `_aircraft`/`_interference`/`generated_volumes`, or correct the key. A per-call memo must live and die inside `regeneration_report` (no module-level state that survives between ops; mesh files and params can change between calls).

## Constraints
- Byte-identical outputs: the op's returned rows/messages (`regenerated ...: mass a -> b g, CG ...`, `moved N part(s), M joint(s); interference: X new, Y cleared`), `plane.yaml` and `CHANGELOG.yaml` after a set are identical to today's. No numeric rounding change.
- No change to `standards/`, schemas, `docs/` (no new op, no signature change visible to the CLI/MCP; internal helper signatures may take an optional keyword, default keeps old behaviour).
- No change to pocket geometry or cutter-pose merging (separate decision).
- Edit only `core/hangar/geom/resolve.py` (and `core/hangar/geometry.py` or `core/hangar/geom/sweeps.py` only if step 1 shows the cause lies there) plus the new test file.

## Tests first
New file `tests/test_set_before_cache.py` (only new test file). Use a fixture copy of a small generated design with a swept pocket: `designs/concept-a-param` copied to `tmp_path` (it has the wing core with cut_files; check `grep -n cut_files designs/concept-a-param/plane.yaml`; if it has none, use `tests/fixtures/derived-hinge` or the fixture U16.2 tests use: `grep -ln swept tests/*.py`). Tests (names exact):
1. `test_set_result_unchanged`: run the op `design.set` (`from hangar.ops.edit import ...`, as `tests/test_design_edit.py` calls it) for `parameters.span_mm` and compare the OpResult messages/data and the resulting plane.yaml text and CHANGELOG entry against a golden captured BEFORE the code change: record them from the unmodified code into `tests/fixtures/set_before_cache_golden.json` (committed; written once by a one-off script in `.logs/`), then assert equality.
2. `test_wing_core_built_once_per_state`: wrap the wing-core build (the function containing the `kernel.difference` at wing.py:231, patched by name through `monkeypatch`) with a counter; run `regeneration_report(old_text, new_text, plane)`; assert the counter is exactly 2 for the span change (old + new) and exactly 1 for an edit that changes the wing in only one state's resolved content only if that is the case; if the number differs, use the number your step-1 analysis proves and write the reason in the test docstring.
3. `test_repeat_set_not_stale`: two consecutive reports on texts that differ in span (940 then 960) give the volumes/mass of each respective span (no stale cache): compare with a fresh process-level `generated_volumes` on the new text.
Run them before the fix: tests 1 passes, 2 fails (paste the failing counts). Mark all `@pytest.mark.slow` only if the repo's marker rules require it (`-m ""` runs everything in CI).

## Timing (report, not a test)
Quiet machine first: check CPU < 20 % (`powershell -NoProfile -Command "(Get-CimInstance Win32_Processor).LoadPercentage"`, repeat once 30 s apart by running another command in between, not a wait loop); if above 20 %, run the timing anyway and say so. Scratch copy under `C:/Users/trist/AppData/Local/Temp/claude/56ffcdcd7ae967f7/44b963d0-55e7-40b4-ab48-7fb9b502ef73/scratchpad/t180/concept-a-param` (copy `designs/concept-a-param` whole; point `PLANE_DESIGNS_DIR`-style option if the CLI has one, else run `plane design set <path>` with the explicit path as in the dry run). Command: `$PY -m hangar.cli design set <scratch>/ parameters.span_mm --value 940 --why "t180 timing"`; time it on main (before) and on your branch (after), each on a fresh copy, one run each, nothing else running. Expected saving about 30 s (advisor estimate); report the real before/after seconds.

## Export-hash check
Per U16.1-env.md, SLUG `t180-set-cache`, DIRS = every folder under `designs/` (`diff .logs/hash-base.txt .logs/hash-after.txt` must print nothing). Core changes touch geometry caching, so this is mandatory.

## Pass check
- `$PY -m pytest -q -n 0 -m "" tests/test_set_before_cache.py tests/test_design_edit.py tests/test_generated_wing.py` (use `ls tests | grep -i "wing\|sweep\|pocket"` and also run those files): all pass.
- `git diff --name-only main`: only `core/hangar/geom/resolve.py` (and, if step 1 demands, one of `core/hangar/geometry.py`, `core/hangar/geom/sweeps.py`), `tests/test_set_before_cache.py`, `tests/fixtures/set_before_cache_golden.json`.
- hash diff empty; timing before/after pasted; CI green on the pushed branch (`headSha` equals your head); `git ls-files --eol | grep -c "i/crlf"` prints 0.

## Stop rule
Stop and report (do not widen the change) if: step 1 shows the wing core is already built once per state (then the 14 to 15 s twice is two states and the saving must come from elsewhere: report the counts and where the time goes); the fix needs a module-level cache that outlives a call; any golden output or hash changes; or the fix needs to touch pocket geometry or cutter poses (that needs the conductor's OK, T180 note).
