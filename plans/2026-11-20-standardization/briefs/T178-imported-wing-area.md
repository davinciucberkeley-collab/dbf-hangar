# T178-imported-wing-area: concept-a-reborn wing area (decision brief + designs-only fix)

class: easy
ledger: T178 (source reviews/2026-11-25-w34c.md section 34). Environment: `plans/2026-11-20-standardization/briefs/U16.1-env.md`, SLUG = `t178-reborn-reimport`, `<unit>` = `t178-reborn-reimport`, branch `std/t178-reborn-reimport`, worktree `C:/Users/trist/wt/t178-reborn-reimport`. Designs only: no file under `core/` or `standards/` may change.

## Finding (tactician, measured 2026-12-01 on main d38e572; scratch results in `C:/Users/trist/AppData/Local/Temp/claude/56ffcdcd7ae967f7/44b963d0-55e7-40b4-ab48-7fb9b502ef73/scratchpad/t178/`)
The ledger premise ("the gates read the wng-001 core only, no elevons") is wrong for the code. `core/hangar/checks.py::_planform_parts` (line ~1008) measures the component plus its articulated subtree (`_articulated_subtree`, line ~992: attachments that carry `articulation`, i.e. the elevons), and `tier3_aero` (line ~1119) feeds those strips to every planform-dependent gate (wing area, wing loading/stall, static margin and NP). Option (a) is therefore already live. Proof on `designs/concept-a` (same wing, healthy CAD): measured over `wng-001, wng-006-r, wng-006-l` = 200,905 mm2 (-8.9 % vs declared 220,500), stall 11.8 m/s, NP 59 mm = 16.4 % MAC. On `designs/concept-a-reborn` the same code gives 71,618 mm2 (-67.5 %), stall 22.6 m/s, NP 148 mm = 116 % MAC, because the imported wng-001 mesh is hollow inside |y| <= 400 mm: a DBF-Combined CAD defect (the glass-skin seat subtracted the filled skin outline), fixed upstream (AM-084) and re-imported from 559a54f8 according to the PR #15 body. Main still carries the defective be7a25b5 import (`git log -- designs/concept-a-reborn`: e7a42e2).

## Choice and why
Options: (a) count every lifting-surface part (core + elevons); (b) honour the declared planform for mesh designs and report the measured value alongside; (c) both with an agreement check.
Chosen: none as a core change; fix the data.
- (a) is already implemented (above); more code changes nothing for this design.
- (b) and (c) make the declaration drive stall and NP. The `_planform_checks` docstring states the rule: "the aero numbers never come from the declaration". (b) would have hidden exactly this CAD defect (the declared 220,500 mm2 gives a plausible stall). The agreement check of (c) already exists: `T3.planform_matches_geometry` FAILed at -67.5 % and flagged it correctly.
- Core stays byte-identical, so every other design is unaffected by construction.

## Expected after the re-import (PR #15 body, 559a54f8; the builder must reproduce or explain)
| number | concept-a-reborn before (main) | after re-import | concept-a (unchanged) | DBF-Combined |
|---|---|---|---|---|
| measured wing area | 71,618 mm2 (-67.5 %) | about 199,723 mm2 (-9.4 %, WARN) | 200,905 mm2 | 220,000 mm2 (S 0.22 m2) |
| stall (CLmax 0.75, 1,675 g) | 22.6 m/s | about 13.4 m/s (computed: sqrt(2 x 16.43 N / (1.225 x 0.1997 x 0.75))) | 11.8 m/s | 13.77 m/s |
| NP (wing alone) | 148 mm (116 % MAC) | 59 mm, static margin 16.4 % | 59 mm, 16.4 % | 38.2 mm (47 mm with prop term, SM about 10 %) |
| tail volume | not applicable (flying wing) | not applicable | not applicable | not applicable |

The remaining gap to DBF-Combined (NP 59 vs 38 to 47 mm; area -9.4 %) is the wing-alone model and trailing-edge chord that no part covers: a model difference, not a defect, and out of scope.

## Baseline impact (no core change)
- c0-a1, c0-a2, c0-a3, c0-lift-cruise, c172-rc, concept-a, concept-a-param, concept-a-test-refactor, example-tailsitter-wing, tiltwing-cakir (the generator designs included): unchanged (no file and no code touched).
- concept-a-reborn: `designs/concept-a-reborn/baseline.json` changes (PR body: 101 known, FAIL 19 / SKIP 82, 0 regressions after the re-import).

## Steps (follow `plans/2026-11-20-standardization/u4.40/dillon-import-guide.md` Steps 0 to 7 and 9; skip Step 8 (ledger import: Tristan only) and Step 10)
1. Worktree per the env file. Confirm the DBF-Combined source commit is reachable: `git -C <DBF-Combined checkout> cat-file -t 559a54f8` prints `commit`. If not, STOP.
2. Before any change record the "before" numbers: `$PY -m hangar.cli validate designs/concept-a-reborn --tier 3 --format json --out .logs/before.json`, then grep the messages `wng-001: declared`, `wing loading`, `MAC (NP`.
3. Re-import with the guide's command from 559a54f8 into `designs/concept-a-reborn`; redo the `plane design set` edits listed in the PR #15 body (description; motor `max_thrust_n` 11.70 N on the four motors) so CHANGELOG.yaml records them.
4. Validate (`--tier all`), then `plane baseline check` for concept-a-reborn: 0 regressions; update its baseline as guide Step 7 says.
5. "After" numbers: repeat step 2 into `.logs/after.json`; paste the before/after table in the report.
6. PROVENANCE.md: update the concept-a-reborn rows to 559a54f8 (only those rows).

## Tests
No new test. Run and paste: `$PY -m pytest -q -n 0 tests/test_knowledge.py`.

## Export-hash check
Per U16.1-env.md with SLUG `t178-reborn-reimport`; DIRS = every folder under `designs/` except `concept-a-reborn`. `diff .logs/hash-base.txt .logs/hash-after.txt` must print nothing. (concept-a-reborn is expected to change; report its new validate summary instead.)

## Pass check
- `git diff --name-only main` lists only paths under `designs/concept-a-reborn/` and `PROVENANCE.md`; none under `core/`, `standards/` or another design.
- After-run: the wng-001 `T3.planform_matches_geometry` delta is between -12 % and -7 % (not -67.5 %); stall between 12 and 15 m/s; NP between 40 and 70 mm; no 116 % static margin.
- `plane baseline check` for concept-a-reborn: 0 regressions. CI green on the pushed branch (`headSha` equals your head).

## Stop rule
Stop and report (do not hand-edit meshes or plane.yaml) if: 559a54f8 is not reachable; the re-import exits non-zero or `fallback` is not `[]`; after the re-import the wing area delta is still outside -15 % to -5 %; or any other design's hash changes. Do not change thresholds or `_planform_parts`.
