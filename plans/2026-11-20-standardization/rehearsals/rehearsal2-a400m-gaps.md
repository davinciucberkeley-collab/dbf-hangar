# Rehearsal 2 gap log (A400M)
1. design apply edit-file format (append/add/set/remove + value) is not in docs/cli.md or team-guide; found by reading core/hangar/ops/batch.py.
2. design remove cannot delete a mid-list element ("cannot remove without rewriting other text"); had to rm -rf the design folder and rebuild (needed twice).
3. Lists cannot be replaced with `set` (scalar only); workaround: set on indices (components[id].position[0]).
4. propulsion block is required on motor components; schema error only; not in team-guide recipe (axis [-1,0,0], role, max_current_a, prop_diameter_mm).
5. Library mesh parts are not centred on their envelope: tattu battery mesh origin is offset (-43,-8,-4 mm); FC joint 7.7 mm off. Placement needs trial.
6. cad overlay changes gate results on this PC (motor shaft 54 mm vs 36 mm envelope broke nac-motor embed); CI has no overlay. Validate with PLANE_CAD_OVERLAY=off for reproducible results.
7. tail_surfaces T layout: stab sits on fin top by construction, so rudder top and elevator always overlap (~2400 mm3); workaround: shorter fin_height on the rudder component only. tails.py docstring still says separate elevator/rudder are not modelled (stale).
8. Elevator is one component across both halves on a swept stab (hinge line is a V); single revolute axis along y is approximate; no per-side elevator.
9. wing hinge axis is straight along y or approximated; swept hinge lines need hand-computed axis vectors.
10. Library parts have no price; BOM unit_cost_usd left empty, T8 budget warn lists all lines; 8 blade prop has no library part (stand-in APC 2-blade BOM line).
11. T3.static_margin 150% MAC for T-tail transport (tail volume 1.1, real CG at 25% MAC): provisional band, fuselage not modelled.
12. T6.ratio needs a trial value first (no expect = unchecked, WARN T6.link only); 2 calls per mechanism.
13. No image render op: cannot look at the model from the CLI; checks are numeric only.
