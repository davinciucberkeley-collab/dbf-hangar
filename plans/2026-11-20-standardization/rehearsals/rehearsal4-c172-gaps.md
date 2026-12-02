# Rehearsal 4 gaps (c172-rc)
1. Propulsion schema requires max_thrust_n; no source for MN3510 thrust (page gives power/current only). Wrote placeholder 1 (not a rating). A field-absent / pending option is missing.
2. Library props are solid envelope discs (APC 9x6E = 229 mm vs scale 191 mm): used the propeller generator instead, with estimated chords; needs a scale prop part or a prop-shaped library model.
3. No servo fits a 1:10 wing (14 mm thick): aileron servos hang under the wing. Library servos have no rotated/low-profile variant.
4. Pushrod modelled as a rigid child of the arm: long rods sweep through the fuselage at 5 deg; had to add sweep slits (cavities) in the fuselage and cut arm travel to +-10 deg. A rod with a slider/ball end would be needed.
5. Reference sheet: wing root top at 2.0 m vs fuselage top 2.19 m conflict; aileron/flap/elevator/rudder spans and hinge fractions, tail airfoil, fin thickness, gear leg diameter, strut diameter unknown (estimates labelled in descriptions). Flaps omitted (no data).
6. Clipping rules: embed_ok limit (35% / >=99% inside) made cavities z-extent critical (0.1 mm).
7. BOM verified stamp: library parts carry method webfetch, BOM enum is browser|datasheet|in-hand: left unverified (T8 WARN x17). No prices anywhere (none sourced).
8. wing_panel sweep is linear from root across the inboard rectangle, so measured outboard LE sweep 3.3 deg had to be converted by hand to 1.8 deg.
9. Hinge of a swept elevator: single component spans both halves, hinge line is a V; one axis [0,-1,0] used.
10. Accepted: no (SKIPs: placeholder joint ratings, FEA needs OpenCAE); baseline.json written for the 82 known rows.
