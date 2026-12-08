---
id: t162-engineeringtoolbox-metric-bolt-loads
title: Metric Bolts - Minimum Ultimate Tensile and Proof Loads (The Engineering ToolBox)
authors: The Engineering ToolBox
year: unknown
url: https://www.engineeringtoolbox.com/metric-bolts-minimum-ultimate-tensile-proof-loads-d_2026.html
type: website
retrieved: 2026-12-07
verified: true   # opened 2026-12-07 via WebFetch; M3 and M4 rows read from both tables
---

## Summary
Opened the page and read its two coarse-thread tables (minimum ultimate tensile load and proof load) for classes 8.8 and 12.9. These give bolt-only loads from the stress area. The page does not discuss joints, pull-out from a printed or tapped part, or nut stripping, so none of its values is a joint rating.

## Usable rules / numbers
- M3 coarse, stress area 5.03 mm2 (table "Metric Bolts - Coarse Threads - Proof Loads", Fp, N): 2920 N class 8.8; 4880 N class 12.9.
- M3 coarse, same area (table "Metric Bolts - Coarse Threads - Minimum Ultimate Tensile Loads", Fm,min, N): 4020 N class 8.8; 6140 N class 12.9.
- M4 coarse, stress area 8.78 mm2 (proof table): 5100 N class 8.8; 8520 N class 12.9. (Tensile table): 7020 N class 8.8; 10700 N class 12.9.
- Page states no joint, pull-out or nut value. Failure mode covered: bolt tensile only.

## How we could use it
- Gives the bolt-only ceiling for CT-M3-SHCS-NYLOC and CT-M3-SHCS-MOTOR (2920 N proof, class 8.8). It is not a joint rating: in printed or plywood parts the joint fails earlier by pull-out or stripping.
- Feeds the bolt side of any joint check; the joint value needs a pull-out source.
