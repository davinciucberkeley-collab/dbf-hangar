# Deck addendum: what is new since 11-25 (3 slides, draft for Tristan)

Every figure is from the plan notes, `reviews/2026-11-26-rehearsal5.md`, merge commit messages, or the 12-01 dry run (`dry-run-2026-12-01.md`). Where the plan says "Tristan to look", it is not claimed as done. Nothing here is a flight result.

## Slide A: Real mechanisms on the c172-rc (U16.1, U16.4; merged on main)
- Control surfaces are driven by generated linkages: servo arm, pushrod, control horn and pin, written by `plane design add-linkage` (S4, 904ae3f; kinematic four-bar solve S1, c2230e1 and e71ba7b). The c172-rc ailerons, elevator and rudder have four_bar mechanisms (`design get designs/c172-rc --key mechanisms`, 12-01).
- Throws are now C172-like against FAA TCDS 3A12 (decisions D122, D124, D126; merge cb0eb08, W34-R2 ACCEPT): elevator 29 up / 22 down (TCDS 28 / 23), rudder 19 / 16 (TCDS +-17.7), ailerons 19.8 up / 15.2 down (TCDS 20 / 15) with differential. Before this the surfaces moved about 5 deg (plan U16.4 step 1).
- Hinges with a gap, bevel and knuckles (S6; hinge gap 1.0, bevel, 3 knuckles, ea9ec65). Tail hinges can now be generated (`hinge_from: generator`, T174, 67cb9e9).
- Wheels are separate parts on continuous axle joints, 3 on c172-rc (S2, 5a777a6; wheels clear the ground, D116).
- Hollow fuselage (S9c, ea9ec65): mass 720 to 616 g, static margin 13 % MAC (plan U16.1 step 3).
- Wires: 6 routed harnesses on c172-rc, as tubes between connectors (S8, c4dcb5f; D121), plus clevises and screw heads (S9a, S9b, 732a1c2).
- Where it stops (say it): the micro servos in the library have no `frames` (T173 open); internal parts on a hollow shell have no placement op yet (T176 open, design seat D127 planned). Tristan looked in Studio on 11-26 (P312): "not perfect, many problems remain".

## Slide B: Studio, readable scorecards and the fifth rehearsal (U19.1, U19.2, rehearsal 5)
- Studio (U19.1, merged B0 to B8): explode slider by assembly level (B4, 221b3d9), see inside the plane with x-ray that ghosts everything except battery, ESC, servo, receiver, flight controller, motor, harness, wire and sensor parts (B3, 79fb2c6, D106), measure tool and view cube (B8, 211ebdb), part tree and inspector (B2, 84c3b7e), colour by check status (B6b, 004b1a6), play mechanisms with a timeline (B4; the Physics tab is folded in), move-and-Apply that writes through `design set` with `--why` (B5, 53e842f). Tristan's look on 11-26: not perfect, parked (P312).
- Readable scorecards (U19.2, d73769a, aa0a32a, 5bec88c): each row has a plain-language name, what was measured and the limit with its source, and a "Fix:" hint; markdown scorecard (`plane design validate`, readable by default on 12-01) and the Studio Scorecard tab group by problem; JSON output unchanged. Spec measured 1225 rows in 50 check families, 355 non-PASS (u19.2/spec.md). Today's a400m-rc scorecard prints `**Summary:** 0 FAIL, 30 WARN, 106 not checked, 4 not applicable, 181 PASS.` (12-01 dry run).
- Fifth rehearsal (reviews/2026-11-26-rehearsal5.md, draft PR #14): a 1:10 Cessna 172 from a blank design, about 51 min, about 112 plane calls, no hand edit of `plane.yaml`; final `validate --tier all`: 0 FAIL, 19 WARN, 80 SKIP, 167 PASS; mass 629 g, static margin 8.6 % MAC, 4 mechanisms and 6 harnesses passing. Compare rehearsal 3: A400M 55 min, about 75 calls, 0 FAIL. First full validation in rehearsal 5 had 24 FAIL, then 0.
- What the rehearsal found (22 gaps in the log) and what is already fixed on main (bf2237d): tail `hinge_from` (T174), `add-linkage` now reports follower angles on a jam, has `--dry-run` and a sign table (T175), `design new --blank` starts at PDL 1.3 and `design propose` warns on a stale baseline (T177). Still open: a micro servo with frames (T173), internal part placement on a hollow shell (T176). Honest limit as before: about 70 of the 80 SKIPs are joint-rating placeholders, not invented numbers.

## Slide C: concept-a-reborn import (T178, PR #15)
- Dillon's concept-a-reborn, imported from DBF-Combined as a design (PR #15, merged 9fa7147 on 12-01 with Tristan's order P326; W34-R3 ACCEPT 34).
- Re-imported at DBF-Combined 559a54f8 after the D-266 wing core fix (ddd8094, W34-R3 ACCEPT 35): planform error -67.5 % to -9.4 %, stall speed 22.6 to 13.5 m/s, FAIL 43 to 19 (merge commit message). Those are import-time numbers measured from the core mesh only; they are not flight data and the 19 FAILs remain open.
- Ledger: 58 DBF-Combined decisions imported (D-127, D-128, D-212 to D-264; commit e0ea701).

## Suggested live-demo change (under 60 s, timed 12-01)
Replace step 5 (concept-a-param span change: set + mass + tier 1 took 188 s on 12-01, against 71 s on 11-25) with a dry-run linkage on c172-rc, which shows the new mechanism work and writes nothing:

```
plane design add-linkage designs/c172-rc --servo servo-elev --hinge tail-elevator --station 45 --dry-run --why "demo"
```

Measured 17.6 s (2026-12-01, fresh clone of main 0f60730, overlay off). Output: `dry run, nothing written: tail-elevator: ratio -0.75, rod 150.07 mm, tip [585.1746, 0.9566, -10.8], pin [734.7242, 13.5, -10.8], deflection 15.03 deg`, and `git status` shows no design change. Say: "this solves the servo, rod and horn geometry for the elevator and reports the throw before anything is written." Note: these are the default arm settings; the committed elevator linkage is tuned for 29/22 (ratio -0.59 in its mechanism), so do not call -0.75 the shipped value. Before the room: render `design render designs/c172-rc --out <dir>/c172.png --view all` (22.6 s) and have the c172-rc scorecard pre-run (the full validate took 177.3 s on 12-01; never live). Fallback: show the PNGs and the pre-run output.
