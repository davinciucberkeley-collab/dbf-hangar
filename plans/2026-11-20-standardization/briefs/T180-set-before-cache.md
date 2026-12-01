# T180-set-before-cache: `design set` checks interference only for pairs that can have changed

class: hard (builder-plus)
ledger: T180 (perf; source `plans/2026-11-20-standardization/u14.1/dry-run-2026-12-01.md`, row "Step 5, set"). Environment: `plans/2026-11-20-standardization/briefs/U16.1-env.md`, SLUG = `t180-set-cache`, `<unit>` = `t180-set-cache`, branch `std/t180-set-cache`, worktree `C:/Users/trist/wt/t180-set-cache`. Core + tests only: nothing under `designs/` may change.

(Amended 2026-12-01: the first version assumed the wing core is built twice. The builder's profile shows it is not: there is no repeat build.)

## Problem (profile)
`design set` costs 63.7 s in `_interference` (`core/hangar/geom/resolve.py`, called from `regeneration_report`, resolve.py:160), which runs `checks.interference_rows` (`core/hangar/checks.py:761`) on the old and the new state. Inside: `signed_distance` 48.6 s over 362 calls (`checks._min_distance`, 80 gap calls), `_overlap_volume` booleans 13.4 s. Today `_interference` already restricts both runs to `only` = parts whose geometry/position/rotation signature changed plus the ends of changed joints (`moved`, `changed`), but a span change moves 52 parts, so nearly every pair is still recomputed, though most pairs moved together rigidly.

## Chosen change
Add a pair-level filter. A pair (a, b) has the SAME result in the old and the new state when all of these are equal between the states: (1) mesh content of a and of b, (2) the relative pose inv(T_a) @ T_b (rounded to 1e-6, i.e. `np.allclose(..., atol=1e-6)`), (3) the component `type` of a and b (the "prop strike" wording), (4) the attachment record(s) between a and b (the whole dict: location, articulation, method, embed_ok), (5) both parts exist in both states. Such a pair contributes to neither `new` nor `cleared` (the report is the difference of the two row sets), so it is skipped in BOTH runs. This is equivalent to "reuse the before rows for unchanged pairs" and strictly cheaper; the reported rows must equal a full recompute.

Content key (1): `hangar.geometry._base_key(component, base_dir)` (geometry.py ~line 125; the per-part content hash used by `_BASE_PARTS`). A part whose key is `None` in either state counts as changed (dirty). The mesh-file mtime/size inside the key covers an edited STL.

Option (b), reusing the design's last `validate` output as the before rows: NOT safe, excluded. A validate file is a persistent artifact that may be older than the plane.yaml being edited (hand edits, a different checkout, other thresholds), it covers all tiers and articulation poses rather than the neutral-pose subset `interference_rows` returns, and the rule says no cache across calls.

## Files allowed (nothing else)
1. `core/hangar/checks.py`: `interference_rows(design, std, only=None, skip_pair=None)` and `_contact_and_clash_checks(..., skip_pair=None)`: new optional keyword `skip_pair: Callable[[str, str], bool] | None`. In the attachment loop (after the existing `only` test at checks.py:521) `continue` when `skip_pair and skip_pair(p, c)`; in the broad-phase loop (after the `only` test at ~line 626) `continue` likewise. Default None changes nothing; no other caller changes (`tier1_geometry` must stay byte-identical in output).
2. `core/hangar/geom/resolve.py`: new `_pair_dirty(old: dict, new: dict, base_dir, content_key=None) -> Callable[[str, str], bool]` (returns True when the pair must be recomputed; `content_key` defaults to `hangar.geometry._base_key`, injectable for tests; transforms via `hangar.geometry._transform`), used in `_interference`: `skip = lambda a, b: not dirty(a, b)`, passed to both `interference_rows` calls. Keep `moved` and `changed` and the `only` set exactly as they are (they decide the reported `moved`/`joints`).
3. `tests/test_set_interference_pairs.py` (new).
No `designs/`, `standards/`, `docs/`, schema, ops signatures. No module-level or persistent cache; the dirty-pair function lives for one `_interference` call.

## Tests first (write, run, paste results, then code)
1. `test_pair_dirty_three_boxes` (pure, no geometry build): old/new dicts with components `a`, `b`, `c` (position and `geometry` only, `type: structure`), `content_key=lambda c, base: json.dumps(c["geometry"], sort_keys=True)`. Hand-checkable table, each case a separate assert set:
   - nothing changes: dirty(a,b), dirty(a,c), dirty(b,c) all False.
   - c moves +10 mm in x: dirty(a,c) True, dirty(b,c) True, dirty(a,b) False.
   - a and b both move +10 mm in x, c fixed: dirty(a,b) False (relative pose unchanged), dirty(a,c) True, dirty(b,c) True.
   - a and b both move, a also rotates 5 deg: dirty(a,b) True.
   - b's geometry params change (e.g. size): dirty(a,b) True, dirty(b,c) True, dirty(a,c) False.
   - a type change on c only: dirty(a,c) and dirty(b,c) True, dirty(a,b) False.
   - an attachment a-b whose `location` changes: dirty(a,b) True, others False.
   - c absent from new: dirty(a,c) and dirty(b,c) True.
   - `content_key` returning None for b in the new state: dirty(a,b), dirty(b,c) True.
2. `test_filtered_rows_equal_full_recompute[concept-a-param]` and `[c172-rc]`: for each design, copy it to `tmp_path`, apply a real edit with the op (`design.set` as `tests/test_design_edit.py` does) on a parameter that moves parts: concept-a-param `parameters.span_mm` 900 -> 940; c172-rc a parameter that moves the tail or wing (pick one from `grep -n "parameters:" -A12 designs/c172-rc/plane.yaml`; if c172-rc has none, use `design.set` on a component `position` of one tail part by +5 mm). Run `_interference` twice on the same resolved old/new pair: once with the filter, once with `skip_pair=None` (full recompute, today's path), and assert `inter` dicts are equal, including `moved`, `joints`, `new` and `cleared` (messages included). Also assert the filtered run called `_min_distance` strictly fewer times (wrap with a counter via `monkeypatch`) and, for the span change, that every pair involving `wng-001`, `wng-002`, `fin-001-l`, `fin-001-r` (their content changes) is still computed.
3. Hand-check expectation for the span change (state it in the test docstring after you measure): recomputed pairs = all pairs with at least one of the 4 regenerated parts, plus pairs whose relative pose changed; skipped pairs = pairs of two parts that moved by the same translation or did not move. The number of recomputed pairs must be at most the count with at least one of the 52 moved parts and at least the count with one of the 4 regenerated parts; paste the three numbers.
4. `test_default_unchanged`: `interference_rows(design, std)` with no `skip_pair` returns the same rows as before for `designs/example-tailsitter-wing` (compare to a call with `skip_pair=lambda a, b: False`).

## Timing (report, not a test)
Load check first: `powershell -NoProfile -Command "(Get-CimInstance Win32_Processor).LoadPercentage"`; it must be below 20 %; if not, say so next to the numbers. Scratch copy of `designs/concept-a-param` under `C:/Users/trist/AppData/Local/Temp/claude/56ffcdcd7ae967f7/44b963d0-55e7-40b4-ab48-7fb9b502ef73/scratchpad/t180/` (a fresh copy each run). Command: `$PY -m hangar.cli design set <scratch-copy> parameters.span_mm --value 940 --why "t180 timing"`; one run on main (before), one on the branch (after), nothing else running. Report both wall times and the `moved 52 part(s), 58 joint(s); interference: 0 new, 0 cleared` line (identical in both).

## Export-hash check
Per U16.1-env.md, SLUG `t180-set-cache`, DIRS = every folder under `designs/`. `diff .logs/hash-base.txt .logs/hash-after.txt` must print nothing (`validate` runs `tier1_geometry`, which calls `_contact_and_clash_checks` with the default).

## Pass check
- `$PY -m pytest -q -n 0 -m "" tests/test_set_interference_pairs.py tests/test_design_edit.py` all pass, plus any test file that names `interference_rows` or `regeneration_report` (`grep -ln "interference_rows\|regeneration_report" tests/*.py`).
- `git diff --name-only main`: exactly the three files above.
- hash diff empty; timing before/after pasted; CI green on the pushed branch (`headSha` equals your head); `git ls-files --eol | grep -c "i/crlf"` prints 0.

## Stop rule
If the filtered and the full-recompute `inter` dicts differ on either design, STOP and report the differing rows and the pair signature that was wrong; do not loosen the filter by guessing, and do not ship a filter that is not proven equal. Also stop if any hash changes, if the fix needs a persistent cache, or if the timing gain is under 20 % (report where the time still goes).
