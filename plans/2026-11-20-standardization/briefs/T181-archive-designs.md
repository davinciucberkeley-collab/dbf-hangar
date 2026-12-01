# T181 brief: archive unused designs (D129, P338, P339)
class: hard | role: builder-plus (touches design discovery in core, CI, Studio; no design data changes)

## Choice (a): reuse the existing PDL field `status: retired` as "archived"
Why: schema/plane.schema.json already allows `status: retired`, and exactly the five designs (c0-a1, c0-a2, c0-a3, c0-lift-cruise, tiltwing-cakir) already have it; no other design does. So NO file under designs/ or schema/ changes, no paths move (rejects b: baselines, fixtures, PROVENANCE churn), no new list file (rejects c: second source of truth). Export hashes and baseline.json of every design stay byte-identical.
Stop rule trigger: if you find a design with status retired that is not one of the five, or the conductor wants a distinct `archived` value, stop and report.

## Behaviour (P339: CI does NOT validate archived designs)
- `list_designs(include_archived=False)` in core/hangar/design.py: reads each plane.yaml with yaml.safe_load, skips top-level `status == "retired"` unless include_archived. New `archived_designs()` returns the skipped plane.yaml paths.
- `plane design list` hides them; `plane design list --all` shows them (status column shows retired). Same flag on op design.list (`all: bool`).
- `plane baseline check --all` (and update --all) walk only non-archived; the md/text report adds one line per archived design: `<id>: archived, skipped`. Exit code unchanged.
- `plane build-index` (pages.yml) skips archived by default; add `--archived` to include them. Pages therefore no longer export them.
- Studio (core/hangar/studio.py scan, viewer/app.js list): scan adds archived designs as metadata-only entries (`archived: true`, no check queued, no glb); the picker hides entries with archived true unless URL has `?archived=1`; with the param they show tagged "archived" and are not clickable for 3D (message: run `plane design validate designs/<id>`).
- CI guard (cheap, kept): a new test parses every archived plane.yaml and validates it against schema/plane.schema.json only (T0, no mass/geometry/export). Cost: milliseconds. Nothing else runs on them in CI.
- On demand locally: `plane design validate designs/c0-a1`, `plane mass`, `plane export` with an explicit path still work unchanged (path-based, not list-based).

## Files allowed
core/hangar/design.py, core/hangar/ops/design.py, core/hangar/cli.py, core/hangar/studio.py, core/hangar/ops/morph.py (only if it must skip archived; else untouched), viewer/app.js, viewer/index.html (only if a toggle label is needed), tests/test_archived_designs.py (new), tests/test_pdl.py, tests/test_baseline.py, tests/test_derived_hinge.py, tests/test_gates.py, tests/test_new_design_ci.py (only to swap `DESIGNS_DIR.glob("*/plane.yaml")` for `list_designs()`), team-guide section for design list + docs/ page that documents `design list` (find with grep "design list" in docs/ and team guide; edit only those lines), plans/2026-11-20-standardization/briefs/T181-*.md is not editable. NOT allowed: designs/, schema/, standards/, ledger/, reviews/, PROGRESS.md, plans/.
.github/workflows: no change expected (the commands skip archived themselves); touch only if a step globs designs/ directly (none found).

## Tests first (tests/test_archived_designs.py; write, see them fail, then implement)
1. test_list_designs_hides_archived: no id in {c0-a1,c0-a2,c0-a3,c0-lift-cruise,tiltwing-cakir} in [p.parent.name for p in list_designs()]; all in archived_designs().
2. test_design_list_cli_hides_and_all_shows: CliRunner `design list` lacks them; `design list --all` has all five.
3. test_baseline_check_all_skips_archived: output contains `c0-a1: archived, skipped` and exit code 0.
4. test_archived_still_parse_t0: each archived plane.yaml validates against schema/plane.schema.json (jsonschema only).
5. test_archived_validate_on_demand: `plane design validate designs/tiltwing-cakir` runs (no crash on load; do not assert pass).
6. test_studio_picker_hides_archived: Studio scan entries for the five have archived true and no queued check; a node/py check or string-level test that viewer/app.js filters `d.archived` unless `archived=1` in location.search (follow how existing viewer tests are done; grep tests/ for app.js).
7. test_build_index_skips_archived: with --design omitted and tmp out dir, index.json ids exclude the five; with --archived they appear as entries.
Existing enumeration tests (test_pdl, test_baseline:340, test_derived_hinge:109, test_gates:364, test_new_design_ci:18) must use list_designs() so they skip archived.

## Docs and team-guide line
Add to the team guide design-list section and the docs page for `plane design list`: "Designs with `status: retired` are archived: hidden from `plane design list`, `baseline check --all`, build-index and Studio's picker, and not validated in CI beyond a schema parse. Show them with `plane design list --all`, `plane build-index --archived`, or Studio `?archived=1`. Validate one locally with `plane design validate designs/<id>`. Nothing is deleted."

## Export-hash expectations
Unchanged for all designs (no designs/ edits; export code untouched). `git diff --stat -- designs schema standards` must be empty. Non-archived designs' baseline check output identical apart from the new "archived, skipped" lines.

## CI time saved (estimate; I could not measure)
5 of 11 designs are skipped in validate, baseline check and pages export (about 45% of per-design work in those steps; c0-* and tiltwing are the larger derived multi-component designs, so likely more). Report the real before/after from the validate workflow run time in the PR; if saving is under 20% say so.

## Pass check
python -m pytest tests/test_archived_designs.py tests/test_pdl.py tests/test_baseline.py tests/test_new_design_ci.py tests/test_gates.py tests/test_derived_hinge.py -q  -> all pass
plane design list  (no five ids); plane design list --all (five present); plane baseline check --all --format md (five "archived, skipped"); plane progress --check unaffected.
Full `python -m pytest -q` green. Stop rule: any test needing a file outside the allowed list, or a design/baseline hash change -> stop and report.
