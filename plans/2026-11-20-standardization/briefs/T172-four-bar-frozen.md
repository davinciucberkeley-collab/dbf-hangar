# T172-four-bar-frozen: pin test_c172_t1_kinematic_link_rows to the frozen c172 copy

class: easy
ledger: T172. Environment: `plans/2026-11-20-standardization/briefs/U16.1-env.md`, SLUG = `t172-four-bar-frozen`, `<unit>` = `t172-four-bar-frozen`, branch `std/t172-four-bar-frozen`, worktree `C:/Users/trist/wt/t172-four-bar-frozen`. Tests only: one file changes, `tests/test_four_bar.py`. Nothing under `core/`, `designs/` or `tests/fixtures/` may change.

## Choice and why
Options: (1) point the test at the frozen copy `tests/fixtures/c172-rc-frozen` (what T158 did in `tests/test_generated_tails.py`: `C172 = Path(__file__).parent / "fixtures" / "c172-rc-frozen"`); (2) keep the live design and pin only no-FAIL plus the 5 deg PASS.
Chosen: (1). The test's value is the exact six SKIP rows; (2) drops them. The frozen copy does not move when `designs/c172-rc` opt-ins change, which is the CI break in the ledger.

## Edit (exact)
In `tests/test_four_bar.py`, function `test_c172_t1_kinematic_link_rows` (line ~214 to 226):
1. Replace `load_design(ROOT / "designs" / "c172-rc")` with `load_design(FROZEN_C172)`.
2. Add at module level, once, below the existing imports and `ROOT` (`grep -n "^ROOT" tests/test_four_bar.py`):
   `# T172: pinned to this frozen copy, so opt-ins in designs/c172-rc do not move the SKIP set.`
   `FROZEN_C172 = Path(__file__).parent / "fixtures" / "c172-rc-frozen"`
   Add `from pathlib import Path` only if `Path` is not already imported there.
3. Change nothing else in the function: the six expected message prefixes, the 5 deg PASS and the no-FAIL assert stay.

## Inputs
`tests/fixtures/c172-rc-frozen/` (check `ls tests/fixtures/c172-rc-frozen/plane.yaml`). If the frozen copy gives a different SKIP set from the pinned six, do not edit the set: STOP and report the actual set.

## Pass check
- `cd C:/Users/trist/wt/t172-four-bar-frozen && export PYTHONPATH=C:/Users/trist/wt/t172-four-bar-frozen/core PLANE_CAD_OVERLAY=off && C:/ProgramData/miniforge3/python.exe -m pytest -q -n 0 -m "" tests/test_four_bar.py::test_c172_t1_kinematic_link_rows` prints `1 passed`.
- The same command on all of `tests/test_four_bar.py` passes (paste the summary line).
- `git diff --stat main` shows only `tests/test_four_bar.py` (about 3 lines added, 1 changed).
- CI green on the pushed branch.

## Stop rule
Stop and report if the fixture is missing, the SKIP set differs, or the test needs any other change. No export-hash check (no core or design file changes).
