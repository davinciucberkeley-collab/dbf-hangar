# Rehearsal 2 gap log (C172, W29-G4)
1. design-engineer role has no Write tool: edit files for `design apply` must be made with Bash heredocs (works, undocumented).
2. `design apply`/`design set` set refuses list values: a vec3 `position` or `end` must be changed per index (`components[x].position[0]`). Works, not in docs.
3. `design apply` append to a list that does not exist (mechanisms) fails; first element needs `add: mechanisms` with a `[ ... ]` value. Message is clear; docs/mechanisms.md section 5 says the same for design add.
4. component `type` enum has no control_surface: ailerons are `wing`, elevator/rudder `tail_surface`. Not in team-guide.
5. type motor requires a `propulsion` block (max_thrust_n, axis, role, max_current_a, prop_diameter_mm); not in the "Starting a new concept" recipe. Values for a library motor are unsourced estimates.
6. No CLI to read a component's bounding box. Had to export GLB and load it with trimesh in a scratch script (GLB is metres, y-up: (x, z, -y)). Placing servos/horns needs this. Suggest `plane design bounds <path>`.
7. Fuselage is a solid loft: every internal part (battery, receiver, servo) reports clipping unless the joint has embed_ok. No cavity helper for fuselage_loft.
8. Overlay motor model is 54 mm long vs 36 mm committed: positions tuned on the overlay differ from CI.
9. `design validate --tier all` takes > 2 min on this machine (hit the 120 s foreground limit).
10. library battery tattu-2300mah-4s-75c mesh is a 107x37x36 pack plus a 14 mm lead stub 95 mm off the pack (bbox 124x124x36); the T1 joint point must sit on the pack, not the bbox centre. Lead pokes ~8 mm out of the fuselage side.
11. T2.sim_drop_loads fails on joint rated_load_n that the author must guess (20 N default); fixed by raising ratings with no connection type behind them. Need connection types for glued foam/bolted.
12. T3.static_margin WARN 67.6% MAC for a real-geometry 172 (Vh 0.64): band 5-25% not reachable by a faithful high-wing-tail model.
13. Ratio sign/size: servo arm 6 mm vs horn 16-34 mm gives ratio 0.18-0.37; surface travel needs +-45 deg servo input. Recipe has no sizing guidance.
14. T138 rudder/elevator interference did not appear in the final design (only at +-25 deg hinge range); hinge range limited to +-20.
15. Hinge T1.attachment_overlap on ailerons at +-20 deg (4%) needs embed_ok; ok but undocumented.
16. build-index builds every design (about 8 min) to show one; no --design filter.
17. Visual check impossible from CLI (no PNG render); geometry verified only from exported bounds.
