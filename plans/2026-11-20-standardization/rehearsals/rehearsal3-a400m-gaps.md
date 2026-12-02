# Rehearsal 3 A400M gaps (W29-G5)
1. T3.static_margin with a split wing (core + elevon-part ailerons, type wing, as the guide says): NP 806 -> 829 mm and MAC 228 -> 173 mm vs the same wing unsplit; SM reads 31.7% at CG 774 where unsplit reads 14%. Split tail is counted once, split wing is not. Needs a core fix (advisor).
2. Blunt hinge faces: wing_panel elevon/core, fin/stab rudder/elevator have flat hinge faces; T1.attachment_overlap fails at moderate deflection (aileron -20, rudder 25). Had to shrink travel to -15/+20 and +-15. A cove/rounded nose option would help.
3. Library props/motors are discs/cylinders (representative-envelope); A400M 8-blade prop is not in the library (APC 9x4.5MR stand-in, 9 in is the smallest, forces 1:25 scale).
4. Library parts: joint location tests use the mesh surface, not bbox; rx/fc joints needed trial and error. design bounds does not show library mesh offsets.
5. No way to attach a pair of elevator halves to one servo (one component, one hinge): other half is rigidly carried.
6. design apply: add of a nested key (components[wing].geometry.params.part) works; set on bom.items[id].x works; both undocumented.
7. T6.ratio probe requires writing a wrong ratio first (documented, but two steps per mechanism).
8. T8 verified stamps cannot be made by the design engineer (no browser verification), 17 WARN rows.
