# U20.12 Step 1: `plane design set` wall time on the active designs (T182)

Measured 2026-12-08 by W35-T10 in a throwaway worktree on origin/main 582341e (deleted afterwards, never pushed). Machine was CPU-busy at times, so every number was taken twice. Each design got one harmless numeric set (a mass nudged by a fraction of a gram; designs reset with `git checkout -- designs` between runs, nothing committed).

Commands (PYTHONPATH=<worktree>/core, python = `.venv/Scripts/python.exe`):

- Unprofiled wall (bash `time`): `python -m hangar.cli design set designs/<d> <key> --value <v> --why "u20.12 profile nudge"`
- Profiled: the same with `python -m cProfile -o <d>-<n>.prof -m hangar.cli ...`

| design | key = value | unprofiled wall, run 1 / run 2 | cProfile total, run 1 / run 2 | set_op share (profile) |
|---|---|---|---|---|
| concept-a | `components[avn-001].mass_g` = 8.5 | 2.69 s / 2.39 s | 5.44 s / 5.48 s | 4.72 s |
| concept-a-reborn | `components[avn-002].mass_g` = 28.5 | 2.63 s / 2.33 s | 6.01 s / 6.07 s | 4.86 s |
| c172-rc | `components[motor].mass_g` = 98 | 5.65 s / 5.76 s | 17.44 s (busy) / 8.17 s | 7.45 s (run 2) |

cProfile inflates every number 2 to 3 times; the unprofiled column is the real cost. The 17.4 s c172-rc run 1 was a CPU-contention outlier (run 2: 8.2 s profiled).

## Top cumulative entries (run 2)

concept-a (4.78 s in set_op):
1. `ops/edit.py:62 set_op` 4.78
2. `pdledit.py:178 patch_text` 3.73
3. `ruamel/yaml/main.py:438 load` 3.55
4. `constructor.py:115 get_single_data` 3.55
5. `composer.py:70 get_single_node` 3.28
6. `composer.py:94 compose_document` 3.28
7. `composer.py:110 compose_node` 3.28
8. `composer.py:203 compose_mapping_node` 3.28
9. `composer.py:169 compose_sequence_node` 3.25
10. `parser.py:137 check_event` 2.83

concept-a-reborn (4.86 s in set_op): same shape; `patch_text` 3.22 and ruamel `load` 3.00 (pure-Python YAML parse of a large plane.yaml). No geometry build in the top entries.

c172-rc (7.45 s in set_op), different shape:
1. `ops/edit.py:62 set_op` 7.45
2. `geom/resolve.py:160 regeneration_report` 5.51
3. `geom/resolve.py:134 resolve_design_data` 5.41 (2 calls)
4. `geom/resolve.py:113 fill_generated_mass` 5.37 (2 calls)
5. `geom/resolve.py:22 generated_volumes` 5.36 (28 calls)
6. `geometry.py:143 _base_parts` 5.36
7. `geometry.py:73 _local_parts` 5.25 (13 calls)
8. `geom/registry.py:124 build_component` 5.25
9. `geom/parts.py:247 _fuse_build` 3.44
10. `importers/dbf_geometry.py:302 body_mesh` 3.26 (25 calls); `geom/kernel.py:80 loft` 3.23 (14 calls)

Observation: the T182 target `_from_manifold` / `_min_distance` does not appear in the top entries on any active design. concept-a and concept-a-reborn are dominated by YAML parsing (not a geometry hotspot). c172-rc spends about 70 % in generated-geometry builds (loft, `body_mesh`), but spread across 13 components and 28 volume calls with no single hotspot.

## Studio path

Static read, `core/hangar/studio.py:507-516`: `POST /api/op/design.set` calls `call(name, **kw)` (the same `set_op` as the CLI) and then `studio.scan()`. Same code path, so the same cost plus the scan; not timed separately.

## Recommendation: DROP T182

No active design exceeds the ~8 s bar unprofiled (worst: c172-rc 5.7 s; concept-a and concept-a-reborn 2.3 to 2.7 s). Where time is large (c172-rc) it is spread over many component builds, and the named T182 hotspots are not on any active design's path. The 17.7 s figure came from the now-retired concept-a-param. No brief written.
