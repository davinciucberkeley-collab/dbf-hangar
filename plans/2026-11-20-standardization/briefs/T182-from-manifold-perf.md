# Brief T182-from-manifold-perf: find and remove the redundant cost in `_from_manifold`

class: hard · role: builder-plus · plan: standardization, ledger T182 (follow-up to T180, merge 13f0a50) · rules: exports and baselines must not change

## Environment
- Windows 11 + Git Bash. Use absolute paths only (e.g. `C:/Users/trist/wt/t182-from-manifold/...`); never `../` or `~`: they resolve from the wrong folder inside a worktree.
- Worktree: `git -C C:/Users/trist/dbf-hangar worktree add C:/Users/trist/wt/t182-from-manifold -b std/t182-from-manifold main`; work only there; create nothing outside `C:/Users/trist/wt/t182-from-manifold`.
- Venv per worktree: `python -m venv C:/Users/trist/wt/t182-from-manifold/.venv`, then `cd C:/Users/trist/wt/t182-from-manifold && C:/Users/trist/wt/t182-from-manifold/.venv/Scripts/python.exe -m pip install -e ".[mcp,dev]"`; use that python for every command.
- Venv via uv when `uv` is on PATH: `cd C:/Users/trist/wt/t182-from-manifold && uv venv`, then `uv pip install -e ".[mcp,dev]"`. Plain pip (above) is the fallback.
- CI status: use the GitHub CLI by full path, with the repo given explicitly: `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run list --branch std/t182-from-manifold --limit 1` and `"/c/Program Files/GitHub CLI/gh.exe" -R davinciucberkeley-collab/dbf-hangar run view <id> --json headSha,jobs -q '.headSha, (.jobs[]|.name+" "+.conclusion)'` (`--log-failed` on failure). Never poll api.github.com with unauthenticated curl.
- Brief paths in launch prompts are repo-relative (`plans/<plan>/briefs/<name>.md`).
- `.gitattributes` forces LF (`* text=auto eol=lf`); do not change line endings. After your commit, `git ls-files --eol | grep -c "w/crlf"` must print `0`.
- Edit only the files the brief lists. No repo-wide `sed` or search-and-replace; nothing "while you are there".
- Tests: run targeted tests locally (the files the change touches). CI is the one full run (`pytest -q -n auto -m ""` in `validate.yml`); reviewers judge CI by `headSha`, not by a local full run.
- Logs only under `C:/Users/trist/wt/t182-from-manifold/.logs/`; no other log location.
- Push only the branch named in the brief and wait for CI; never push or merge `main`.
- Never run Python through stdin; write scripts to files under `.logs/` (not committed). Never edit the plan file, `PROGRESS.md`, `ledger/`, `reviews/`.

## Where
Branch `std/t182-from-manifold`; worktree `C:/Users/trist/wt/t182-from-manifold`. Files allowed: `core/hangar/importers/dbf_geometry.py`, `tests/test_perf_from_manifold.py` (new); and `core/hangar/geometry.py` only if step 2 shows a repeat conversion requested from there (name it in the commit body). Not allowed: `designs/`, `standards/`, `schema/`, `ledger/`, `reviews/`, `plans/`, `PROGRESS.md`, any threshold.

## Known failures
none. Context: T180 (13f0a50) measured `_from_manifold` (`core/hangar/importers/dbf_geometry.py:164`) at about 4.5 s per call, 4 calls per `design set` on `designs/concept-a-param` (17.7 s of about 90 s). Wall time is noise on this machine (other processes, little free memory): never use seconds as a pass check; use call counts, profile call counts and tottime ratios.

## Plan coverage
| Item | Status |
|---|---|
| Profile one `_from_manifold` run and find the cause | covered (step 1) |
| Remove the cause without changing any mesh | covered (steps 2-5) |
| `_min_distance` 400-point sampling (T182 "also") | deferred (not a `_from_manifold` cause; conductor opens a follow-up if the profile shows it matters) |

## Exact steps and outputs

Step 0, hashes before any code change. Write `.logs/hashes.py` (not committed): for each of `designs/concept-a-param` and `designs/c172-rc`, run `.venv/Scripts/python.exe -m hangar.cli export designs/<id> --format stl --out .logs/<tag>/<id>.stl` (tag = `before` / `after`; check `plane export --help` for the exact flags), then print `sha256` of every file under `.logs/<tag>/`. Save the output of the first run as `.logs/hashes-before.txt`. These are the "export hashes"; they must be byte-equal at step 5.

Step 1, profile: one run, foreground, no second copy. Write `.logs/prof.py`: `from hangar.design import load_design`; `from hangar.geometry import clear_parts_cache, component_parts`; load `designs/concept-a-param`; `clear_parts_cache()`; run `cProfile.Profile()` around `component_parts(...)` for the wing core component of that design (find its id with `grep -n "wing" designs/concept-a-param/plane.yaml | head`; the T180 profile named "wing core"; if `component_parts` needs other arguments, copy the call from `core/hangar/geometry.py`); then `pstats.Stats(...).sort_stats("cumulative").print_stats(25)` and `.print_callers("_from_manifold")`. Save as `.logs/profile-before.txt`. Put in the commit body (max 6 lines): number of `_from_manifold` calls and their callers (`_boolean` line 183, `_prism` line 204, others); tottime of `_from_manifold`, `_separate_pinches`, `to_mesh`, the `trimesh.Trimesh(...)` constructor, `np.unique`, `np.add.at`; vertex count of the slowest call.
Candidate causes, tested in this order (unproven; the profile decides): (a) the pure-Python loop `for i in range(len(out))` in `_separate_pinches` (pair pass, line ~157) over every vertex of a dense mesh; (b) `np.add.at` (slow) on a dense face array, lines ~140-143; (c) the same conversion repeated for identical inputs (repeat conversion); (d) a cache miss: the same component rebuilt in one `design set`.

Step 2, choose the fix by what step 1 shows:
- (a) dominates: replace the loop with the exact same selection in numpy: first occurrence of each coincident group is kept, every later member gets `+ (0.0, 0.0, PINCH_MM)`: `idx = np.arange(len(out)); _, first = np.unique(inv2, return_index=True); is_first = np.zeros(len(out), bool); is_first[first] = True; mask = (cnt2[inv2] > 1) & ~is_first; out[mask] += (0.0, 0.0, PINCH_MM)`. (`np.unique(..., return_index=True)` returns the lowest index per group, as the loop did.) Bit-identical result.
- (b) dominates: replace `np.add.at(acc, faces[:, k], x)` by per-coordinate `np.bincount(faces[:, k], weights=x[:, c], minlength=len(vertices))`. If this changes any hash at step 5, revert (b) and report.
- (c) or (d): memoise at the narrowest safe point with a module-level cache keyed on the exact inputs, returning a copy; add its clear to `hangar.geometry.clear_parts_cache` (pattern: `tests/test_perf_caches.py`). Never share a cache entry between different `pair_pass` values.
- Cost sits in `man.to_mesh()` / the `trimesh.Trimesh` constructor / manifold3d internals: change no code; report the profile text and stop (escalate to advisor).

Step 3, tests first (new `tests/test_perf_from_manifold.py`; run, see the relevant ones fail on the unmodified code, then implement):
1. `test_separate_pinches_matches_reference` (any fix): paste the CURRENT `_separate_pinches` body into the test file as `_reference_separate_pinches`; build 5 deterministic inputs (`np.random.default_rng(seed)` for seed 0..4: 2000 vertices in a 100 mm cube, 10 % of vertices copied exactly to make pinch pairs, a few triples, 4000 random-triple faces); for `pair_pass` in (True, False) assert `np.array_equal(new, reference)` (exact).
2. For fix (a) or (b): `test_separate_pinches_has_no_per_vertex_python_loop`: run `_separate_pinches` on 200 000 vertices (rng seed 0, 30 % exact duplicates, 400 000 random faces) under `cProfile.Profile()`; assert `pstats.Stats(p).total_calls < 5000` (the loop version makes over 200 000 calls; a count, not a time). For fix (c) or (d): `test_second_build_does_not_reconvert`: monkeypatch a counter around the module's `_from_manifold`, build the same component twice (cache cleared once before the first), assert the counter increments exactly once for the second build.
3. `test_export_hash_unchanged`: skipif `designs/concept-a-param` is missing; computes the sha256 of its STL export as in step 0 and compares with a literal dict pasted from `.logs/hashes-before.txt`. Mark `@pytest.mark.slow` if it takes over 30 s (CI runs `-m ""`).

Step 4, implement the chosen fix (smallest change, allowed files only).

Step 5, verify: run `.logs/hashes.py` with tag `after` into `.logs/hashes-after.txt`; `diff .logs/hashes-before.txt .logs/hashes-after.txt` must print nothing. Rerun `.logs/prof.py` into `.logs/profile-after.txt`. Commit body: `_from_manifold` call count before/after and `_separate_pinches` tottime before/after as a ratio (after/before). Acceptance: hashes identical, new tests pass, and either fewer `_from_manifold` calls or the `_separate_pinches` tottime ratio below 0.5 (otherwise you stopped under the stop rule).

## Pass check
```
cd C:/Users/trist/wt/t182-from-manifold
.venv/Scripts/python.exe -m pytest tests/test_perf_from_manifold.py tests/test_perf_caches.py tests/test_baseline.py -q -n 0
.venv/Scripts/python.exe -m hangar.cli baseline check --all --format md
```
tests pass; baseline check exits 0, 0 regressions (several minutes; run once in the foreground with a 600000 ms timeout, or per design with `designs/<id>` paths if it times out). `diff .logs/hashes-before.txt .logs/hashes-after.txt` empty. `git diff --stat -- designs standards schema` empty.

## Commit
One commit `T182: _from_manifold <cause found> (calls A -> B, tottime ratio R)` plus trailers (agent attribution line, then `Co-authored-by: Tristan Hottier <185231225+TristanHottier@users.noreply.github.com>`). Push the branch, wait for CI, report headSha and the before/after numbers.

## Stop rule
Any export hash or baseline.json differs: revert that edit and report which hash and which edit. The profile shows the cost inside manifold3d / trimesh internals, or the fix needs a file outside the list or a threshold: stop and report the profile text (escalate to advisor). Never run two copies of a long command.
