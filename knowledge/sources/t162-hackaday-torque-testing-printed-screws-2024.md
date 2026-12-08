---
id: t162-hackaday-torque-testing-printed-screws-2024
title: Torque testing 3D printed screws (Hackaday, 2024)
authors: Hackaday (article author not checked)
year: 2024
url: https://hackaday.com/2024/12/03/torque-testing-3d-printed-screws
type: website
retrieved: 2026-12-07
verified: true   # opened 2026-12-07 via WebFetch; article text read, no video
---

## Summary
Article on a torque test of 3D printed screws in FDM PLA. The test measures torque to failure, not an axial pull-out force in newtons. The failures happened in the threaded part of the printed screw, and the article notes that most readings fell below the tester's calibrated range. Screw size is not stated.

## Usable rules / numbers
- FDM PLA, printed screws, lowest failure torque: 11 in-lb (1.24 Nm); failures almost always in the threaded part of the fastener (article, results section). Screw diameter and length not stated.
- Horizontally printed PLA screw: about 145 in-lb (article, results section); failure mode not described.
- No pull-out force in N or lbf, no M3 value, no PETG or plywood value (article text).

## How we could use it
- Failure mode for printed threads is thread failure in the printed part, so a printed-thread joint is a plastic-limited joint, not a bolt-limited one.
- Torque only; cannot convert to a rated_load_n without a screw diameter and thread geometry.
