# U20.4 Step 1: test and CI audit (W35-A2, advisor, 2026-12-07, main ec3b4db)

Method: CI step and job times from `gh run view <id> --json jobs`, pytest summary lines from `gh run view <id> --log`. CI does not run with `--durations` (W24 review suggestion 3 was never done), so the per-test numbers are local runs, one file at a time (`-n 0 --durations`, Tristan's PC, which was loaded at the time). The rest is estimated from job times, as the brief allowed. Test count is 2,057 items (`pytest --collect-only -q -m ""`).

## 1. Where CI time goes

| | run 46842939490 (main, green) | run 46841411144 (main, green, overlapped another run) |
|---|---|---|
| Run wall time | 19:50 | 25:06 |
| Critical path | windows shard 1: install 61 s + unit tests 911 s + baseline check 162 s | windows shard 1: unit tests 1,046 s + baseline check 344 s |
| Unit-test step per shard, ubuntu 1/2/3 | 569 / 514 / 549 s (total 1,631 s) | 717 / 782 / 499 s |
| Unit-test step per shard, windows 1/2/3 | 911 / 760 / 511 s (total 2,181 s) | 1,046 / 781 / 781 s |
| `plane baseline check --all`, run in series after shard 1, both OSes | ubuntu 105 s, windows 162 s | ubuntu 230 s, windows 344 s |

- **Growth since U8.2.** Run 45321467502 had 979 tests: 523 s on ubuntu, 311 s on windows. There are now 2,057 items. Summed unit-test time is 3.1x that on ubuntu and 7x on windows. 114 of the 166 test files were added after the U8.2 merge d6212ea (`git diff --diff-filter=A d6212ea..HEAD -- tests`).
- **Shard balance.** The windows shards are uneven (911 vs 511 s, 1.78x). The `_HEAVY` list was tuned on 11-25 and does not include the slowest test found here.
- **Slowest tests measured locally:**
  - `test_applicability.py::test_design_verdicts_unchanged_against_main`: 169.2 s. It is one serial test that runs `run_gates(..., 9)` on 8 designs, 6 of them archived. It runs in shard 2 and is not in `_HEAVY`.
  - `test_viewer_model.py`: 342 s for 74 tests, about 4.6 s each. Each test opens a fresh page.
  - Studio starts per test (`studio_base` setup): 11.1 s, 11.4 s and 16.3 s.
  - `test_model_mode_has_one_canvas`: 25.3 s setup.
- **Earlier heavy tests.** These are from U8.2 brief §1, measured before the tier-1 memo: `test_baseline` guard 62 s on CI; `test_pdl` migrate same-verdict [concept-a] 104 s; `test_gates` program constraints [concept-a] 86 s; tiers 0-5 [concept-a] 71 s; `test_discipline_gates` concept-a 59 s; `test_bench` subprocess runs about 9 s each (25 of them).

## 2. Fold and delete candidates

| Group (same check) | Remove or fold | Test that keeps the coverage | Saves |
|---|---|---|---|
| A. Whole-design verdict guards | Delete `test_applicability::test_design_verdicts_unchanged_against_main` (dated fixture, which itself says to regenerate after the 12-08 flip) | CI step `plane baseline check --all` (verdicts of the active designs); `test_applicability::test_baseline_ignores_not_applicable`, `::test_tier_status_ignores_not_applicable_rows`, `::test_vtol_design_unchanged` (applicability logic) | 1 test, 169 s local |
| A | `test_gates::test_tiers_0_5_unchanged_for_committed_designs`: drop the 7 archived ids (`_COMMITTED` globs `baseline.json`), keep the 3 active ones | Active ids: the baseline check step | 7 items, roughly 5-20 s each, estimate |
| A | Delete `test_pdl::test_every_committed_design_migrates_to_1_1_with_same_verdict` (3 ids, 2 full validates each). `migrate()` only rewrites `schema_version` (`core/hangar/migrate.py:13-23`) | `test_pdl::test_migrated_tier0_results_match_for_every_design`, `::test_migrate_does_not_mutate_input_and_is_idempotent`, `::test_bump_changes_only_the_version_line_of_every_committed_design` | 3 items; concept-a alone was 104 s |
| A | Fold `test_gates::test_program_constraints_apply_to_every_active_design`, `test_baseline::test_every_fail_or_skip_names_its_subject_or_is_design_level` and `test_discipline_gates::test_existing_gate_rows_fire_concept_a` into one parametrized `test_active_design_card[d]`: one validate per design, all three asserts | The folded test | 2 of 3 validates per active design; roughly 150-250 s local, estimate |
| B. Studio and browser setup | `test_viewer_model::test_apply_writes_one_position…`, `::test_apply_two_parts…` and `::test_revert_leaves_the_file_byte_identical` become one flow (apply, check, revert) on one Studio | The folded test keeps all asserts | 2 Studio starts, about 25 s |
| B | `test_viewer_model` read-only tests: share one page per design (module scope, reload via hash) instead of `browser.new_page()` plus `goto` per test | Same tests, same asserts | Estimate 150-200 of the 342 s |
| C. Pinch and pair pass (4 files, 16 tests) | `test_u135_reimport_identity::test_part_mesh_tries_without_pair_pass_first` | `test_importer_pair_pass::test_first_attempt_never_runs_the_pair_pass_for_any_body` (same spy, wider) | 1 test |
| C | Merge `test_u440_pinch_pairs`, `test_u440_stl_weld`, `test_u135_reimport_identity` and `test_importer_pair_pass` into one topic file | `test_u440_pinch_pairs::test_separate_pinches_is_identity_without_pairs` and `test_u440_stl_weld::test_mesh_without_pairs_is_unchanged` stay (different functions) | 3 files, about 0 s |
| D. Per-bug tests | 21 `mutate` tests in `test_review_regressions.py` (b4…n6) become one table `test_mutation_fails[case]` | The table, one row per old test | About 0 s (each row still validates); count only |
| D | `test_bench` T101 replay refusals (`test_replay_refuses_*` x5, `test_grade_replay_fails_*` x3) become rows of the existing parametrized `test_replay_refuses_a_log_line_that_cli_would_not_write` | That test | About 0 s |
| D | `test_round3` (4), `test_round5` (36), `test_g1_followups` (8) are files named after review rounds; move each test into its topic file (point_mass, planform, hinge, gates) | Same tests | 0 s; 3 files |
| E. Test-infrastructure tests | If sharding moves to measured durations, delete `_HEAVY`, `missing_heavy` and the 4 `_HEAVY` tests in `test_ci_config.py` | Shard union/no-overlap check (U8.2 pass check 2) | 4 tests plus about 25 lines of conftest |

About 136 tests are tagged with a bug or task id: 96 have a `# T…`/`# B…` comment on the `def` line, and 40 have a `test_b9_`/`test_n2_`-style name. Groups C and D are the pattern R48 describes. They cost almost no CI time; the time is in groups A and B.

## 3. Change-scoped testing design

- **Map.** `tests/areas.yaml` maps path globs to test files, and `harness/ci/select_tests.py` reads it. `validate.yml` runs the selection on `std/**` pushes and PRs only.
- **Selection rule:**
  - Any change under `core/**`, `schema/**`, `standards/**`, `pyproject.toml`, `tests/conftest.py`, `tests/testutil.py` or `.github/**` runs everything.
  - Any path that no area matches runs everything.
  - A changed test file always runs itself.
- **Claims graph.** It has no edges to tests (claim → calc → parameter inside one design). Adding test edges would be an addition, so use it only for designs: on a designs-only PR, run `plane claim check designs/<id>` and `plane baseline check designs/<id>` for each changed id, not `--all`.
- **Designs-only PR** (for example `designs/c172-rc/**`): run the 11 files that enumerate designs (applicability, archived_designs, baseline, build_index_design, cad_overlay_guard, cli_startup, derived_hinge, gates, new_design_ci, opencae_rows, pdl), the 3 that name the id (derived_hinge, lazy_mass, set_interference_pairs) and `test_yamlfast`, filtered with `-k <id>` where they are parametrized. That is about 15 of 166 files. For concept-a it is 25 files (grep of the id; the count includes the concept-a-frozen fixture). It skips viewer, Studio, bench, harness, docs and adapters. Estimate: about 20 min down to about 4-5 min.
- **Viewer-only PR** (`viewer/**`): run `test_viewer_model`, `test_viewer_static`, `test_archived_designs`, `test_team_guide_studio`, `test_seed`, `test_ci_config`, `test_cad_overlay_guard` and `test_team_ops` (the files that reference `viewer/`). Skip the baseline check step. Estimate: about 6 min, from 342 s local for `test_viewer_model` spread over 4 workers, plus setup.
- **Safety net.** Every push to main already runs everything (D65); keep that. Add a nightly `schedule:` full run on main for both OSes. The merge rule T151 only accepts a full run.

## 4. Conflicts found in the ledger

1. **R48/R50 (run only what a change affects) vs D65.** D65 says "no not-slow subset on std/** pushes", and the U8.2 pass check says "no test dropped from main's full run". Scoped runs on std/** and PRs need D65 amended (Tristan). Folds that name the test keeping the coverage stay within D65.
2. **R48 vs the TDD contract.** `.claude/agents/builder.md:14` and `builder-plus.md:14` say "write the failing test exactly as the brief gives it", and the tactician pass check uses node ids. Together these produce one new test function per bug. Fix: the tactician names an existing test to extend (a new parametrize row or assert); a new function needs a one-line reason (R50 applied to tests).
3. **T151 and D118 vs scoped runs.** Merging needs the head's own green run that includes current main. A partial run must not count, so the scoped run is for std/** feedback only, and merge and integration branches run everything.
4. **D133/D129 vs the tests.** D133/D129 archive designs ("tests that enumerate designs adapt"), and `plane baseline check --all` skips archived designs. But `test_gates._COMMITTED` and `design-verdicts.json` still validate 7 and 6 archived designs on every run. Decide whether archived designs are guarded or not; right now it is inconsistent.

## 5. Build order for Step 2

1. **S2-1 CI layout, no test change** (builder; `.github/` and `tests/conftest.py`):
   - Add `--durations=30` to the unit-test step.
   - Move `plane baseline check` into its own job that runs in parallel with the unit tests (ubuntu only by default; windows is a decision).
   - Put `test_design_verdicts_unchanged_against_main` into `_HEAVY` until S2-2 deletes it.
   - Saves about 6 min on 46842939490 (critical path 19.8 to about 14 min: windows 2,181 s / 3 is about 727 s, plus setup) and about 9 min on 46841411144.
2. **S2-2 Fold the verdict guards** (group A; `tests/` only): about 500-700 local worker-seconds, about 1-2 min per OS. Estimate; check with S2-1's durations output.
3. **S2-3 Studio and viewer fixture sharing** (group B): about 200-300 worker-seconds, about 1 min.
4. **S2-4 R50 rule and per-bug folds:**
   - Put the R50 line at the top of `standards/agents.md`.
   - Add the extend-existing-test rule to builder, builder-plus and tactician.
   - Do groups C, D and E.
   - About 0 min of CI; roughly 35-45 fewer test functions and 5-8 fewer files.
5. **S2-5 Change-scoped selection** (section 3), only after Tristan rules on conflict 1. Designs-only PRs about 20 to about 5 min; viewer-only about 20 to about 6 min.

Intent: CI time goes down by subtracting and folding tests (R48, R50), runs are scoped to what a change touches, and conflicts are visible (R51), with every removed test naming the one that keeps its coverage.
Actual: the critical path is 20-25 min. Windows shard 1 plus the serial baseline step sets it. The per-design verdict checks run 4-5 times over (once more in the baseline step), and Studio and browser setup repeats for every test.
Gap: the time comes from duplicated whole-design validation and repeated fixtures, not from the number of per-bug tests.

Options considered:
- Subtract (group A, archived designs): the biggest saving per line of code.
- Modify (fixture scope, group B): moderate saving.
- Adjust (CI layout, S2-1): the biggest wall-time saving with no coverage change.
- Add (scoped selection): needs the D65 decision.

Recommendation: tactician writes S2-1 to S2-4 now, and S2-5 after the decision.

**Decisions needed from Tristan:**
- (a) Amend D65 so std/** and PRs run a scoped subset, with a full run on main and nightly.
- (b) Are archived designs still guarded by tests?
- (c) Does the baseline check run on ubuntu only?
