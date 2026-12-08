# U20.8 BOM vendor check (T203)

- Date checked (UTC): 2026-12-08 (session started 07:09 UTC)
- Method: web fetch (WebFetch tool), one fetch per unique URL; shared URLs reused across the two designs
- Agent id: W35-S2
- Scope: every BOM line of `designs/concept-a` and `designs/concept-a-reborn` whose `verified` record is dated 2026-11-14 or 2026-11-15 (26 lines and 17 lines)
- Currency: pages show "$" with no currency code; read as USD, not stated on the page
- Verdict rule: CONFIRMED = page opened, item matches, price read. PRICE-MOVED = opened and matches, price differs. UNCONFIRMED = opened but item partly or not matching. BLOCKED = HTTP 403/429.

## concept-a (26 lines)

| design | bom id | url | page opened | item matches part_number | price on page (USD) | unit_cost_usd in plane.yaml | in stock | verdict |
|---|---|---|---|---|---|---|---|---|
| concept-a | p01 | https://store.tmotor.com/goods-388-MN2212-V20.html | yes | partly: page is MN2212 V2.0 but lists KV780 and KV920 variants; KV780 price not isolated | $46.90 (1x motor, no pack note) | 46.9 | unknown (no stock text) | UNCONFIRMED |
| concept-a | p02 | https://www.readymaderc.com/products/details/86771-apc-multirotor-9x4-5-2-blade-4-pack-with-adapter-rings | yes | yes: 4-pack, 2 standard + 2 reverse | $9.40 (4-pack) | 9.4 | yes | CONFIRMED |
| concept-a | p04 | https://www.readymaderc.com/products/details/86873-speedybee-bls-35a-mini-v2-20x20-4-in-1-esc | yes | yes: BLS 35A Mini V2 20x20 4-in-1 ESC | $46.11 (1 ESC) | 45.66 | yes | PRICE-MOVED |
| concept-a | w01 | https://www.readymaderc.com/products/details/tattu-2300-75c-4s1p-xt60 | yes | yes: 2300 mAh 4S 75C XT60 | $37.09 per single pack (BOM qty 2) | 37.09 | yes | CONFIRMED |
| concept-a | w02 | https://www.readymaderc.com/products/details/86179-toolkitrc-m6ac-charger | yes | yes: M6AC charger, 1 unit | $63.34 | 63.71 | no (backorder, Dec 2026) | PRICE-MOVED |
| concept-a | w03 | https://www.readymaderc.com/products/details/tbs-lipo-battery-bag | yes | yes: TBS LiPo bag, 1 unit | $7.61 | 7.61 | no (backorder, Dec 2026) | CONFIRMED |
| concept-a | w04 | https://www.harborfreight.com/30-cal-metal-ammo-can-57767.html | HTTP 403 | not checked | not read | 13.99 | unknown | BLOCKED |
| concept-a | w05 | https://www.readymaderc.com/products/details/premium-silicone-wire-14ga-red-1m | yes | partly: page is 1 m red 14 AWG wire; BOM also covers 2 m black, XT60 5-pair and heat-shrink kit, none on page | $1.99 per 1 m section | 19.94 | yes (red 1 m) | UNCONFIRMED |
| concept-a | w07 | https://www.readymaderc.com/products/details/premium-silicone-wire-20ga-red-1m | yes | partly: page is 1 m red 20 AWG wire; BOM is 2 m red + 2 m black | $0.99 per 1 m section (4 sections = $3.96 by arithmetic, not on page) | 3.96 | yes ("Only 7 left") | UNCONFIRMED |
| concept-a | w08 | https://www.readymaderc.com/products/details/strix-battery-strap-20-300-mm-2pcs | yes | yes: 2 pcs | $1.99 (2 pcs) | 1.99 | yes | CONFIRMED |
| concept-a | v01 | https://www.readymaderc.com/products/details/85660-radiomaster-pocket-radio-controller-expresslrs-elrs-2-4ghz-charcoal-mode-2 | yes | yes: RadioMaster Pocket ELRS TX | $76.99 | 76.99 | yes | CONFIRMED |
| concept-a | v02 | https://www.readymaderc.com/products/details/85670-radiomaster-rp3-expresslrs-2-4ghz-nano-receiver-v2 | yes | yes: RP3 V2 ELRS RX | $22.83 | 23.08 | yes | PRICE-MOVED |
| concept-a | v03 | https://www.readymaderc.com/products/details/87184-holybro-kakute-f405-wing-mini-flight-controller | yes | yes: Kakute F405-Wing Mini | $95.98 | 95.98 | yes | CONFIRMED |
| concept-a | v04 | https://www.readymaderc.com/products/details/86501-tbs-m10q-gps-receiver-with-glonass | yes | partly: TBS M10Q GPS on page; QMC5883 compass not seen on page | $19.76 | 19.76 | yes | UNCONFIRMED |
| concept-a | v05 | https://www.readymaderc.com/products/details/rmrc-digital-air-speed-sensor-pixhawk-ii-2 | yes | partly: airspeed sensor + pitot kit on page; MS4525 model name not seen on page | $59.99 | 59.99 | yes | UNCONFIRMED |
| concept-a | m01 | https://www.readymaderc.com/products/details/85975-emax-es3054-hv-high-voltage-17g-metal-gear-digital-servo | yes | yes: EMAX ES3054HV | $13.99 each | 13.99 | yes | CONFIRMED |
| concept-a | m02 | https://www.readymaderc.com/products/details/rmrc-10pc-pushrod-linkage-set-control-horn | yes | yes: 10 pc pushrod/horn set | $8.99 (10 sets per pack) | 8.99 | yes | CONFIRMED |
| concept-a | r02 | https://www.readymaderc.com/products/details/86475-carbon-fiber-tube-16mm-x-14mm-1m-long | yes | yes: 16x14 mm, 1 m | $27.46 per 1 m | 27.46 | yes (only 1 left) | CONFIRMED |
| concept-a | r08 | https://www.readymaderc.com/products/details/carbon-fiber-tube-12mm-x-10mm-1m-long | yes | yes: 12x10 mm, 1 m | $12.26 per 1 m (5+ bulk $11.65) | 12.26 | yes | CONFIRMED |
| concept-a | r10 | https://www.readymaderc.com/products/details/carbon-fiber-tube-6mm-x-4-5mm-1m-long | yes | yes: 6x4.5 mm, 1 m | $4.40 per 1 m | 4.4 | yes | CONFIRMED |
| concept-a | r03 | https://www.prusa3d.com/product/prusament-petg-jet-black-1kg-nfc/ | yes | yes: Prusament PETG 1 kg | $25.49 (1 kg spool) | 23.99 | yes (4-7 business day prep) | PRICE-MOVED |
| concept-a | r07 | https://www.readymaderc.com/collections/airplanes/build-and-repair-parts/glue-and-epoxy | yes (category page) | yes: Mercury thin CA M5T 1 oz and gap-filling CA M1100G 1 oz both listed | $8.49 + $5.49 = $13.98 (sum of two listed prices) | 13.98 | yes | CONFIRMED |
| concept-a | g01 | https://www.readymaderc.com/products/details/toolkitrc-wm150-watt-meter | yes | yes: ToolKitRC WM150 | $35.31 | 35.31 | yes | CONFIRMED |
| concept-a | b01 | https://www.readymaderc.com/products/details/sunnysky-x2212-kv980-multirotor-cw | yes | yes: X2212 980KV CW, single motor | $15.99 | 15.99 | yes | CONFIRMED |
| concept-a | b02 | https://www.readymaderc.com/products/details/87244-holybro-1045-propeller-set-2cw-2ccw-x500-s500-spare-parts | yes | yes: 1045 prop set, 4 props | $12.29 (4-prop set) | 12.99 | no (backorder, Dec 2026) | PRICE-MOVED |
| concept-a | b05 | https://www.sparkfun.com/load-cell-10kg-straight-bar-tal220.html | yes | yes: TAL220 10 kg load cell | $12.95 | 0.0 (by design, priced inside G02) | unknown (page shows both "In stock" and "Backorder") | PRICE-MOVED (the $0 is deliberate, so the difference is not a price move; flagged for conductor) |

## concept-a-reborn (17 lines)

Shared URLs reuse the page fetched for concept-a above (one fetch per URL). Item judgement is per line.

| design | bom id | url | page opened | item matches part_number | price on page (USD) | unit_cost_usd in plane.yaml | in stock | verdict |
|---|---|---|---|---|---|---|---|---|
| concept-a-reborn | p02 | https://www.readymaderc.com/products/details/86771-apc-multirotor-9x4-5-2-blade-4-pack-with-adapter-rings | yes (reused) | yes: 4-pack | $9.40 (4-pack) | 9.4 | yes | CONFIRMED |
| concept-a-reborn | p04 | https://www.readymaderc.com/products/details/86873-speedybee-bls-35a-mini-v2-20x20-4-in-1-esc | yes (reused) | yes | $46.11 (1 ESC) | 45.66 | yes | PRICE-MOVED |
| concept-a-reborn | w02 | https://www.readymaderc.com/products/details/86179-toolkitrc-m6ac-charger | yes (reused) | yes | $63.34 | 63.71 | no (backorder, Dec 2026) | PRICE-MOVED |
| concept-a-reborn | w03 | https://www.readymaderc.com/products/details/tbs-lipo-battery-bag | yes (reused) | yes | $7.61 | 7.61 | no (backorder, Dec 2026) | CONFIRMED |
| concept-a-reborn | w04 | https://www.harborfreight.com/30-cal-metal-ammo-can-57767.html | HTTP 403 (reused) | not checked | not read | 13.99 | unknown | BLOCKED |
| concept-a-reborn | w05 | https://www.readymaderc.com/products/details/premium-silicone-wire-14ga-red-1m | yes (reused) | no: BOM is a 500 pc heat-shrink kit; page is 14 AWG wire, heat-shrink not offered | $1.99 per 1 m wire (not a kit price) | 6.49 | yes (red 1 m) | UNCONFIRMED |
| concept-a-reborn | w08 | https://www.readymaderc.com/products/details/strix-battery-strap-20-300-mm-2pcs | yes (reused) | yes: 2 pcs | $1.99 (2 pcs) | 1.99 | yes | CONFIRMED |
| concept-a-reborn | v01 | https://www.readymaderc.com/products/details/85660-radiomaster-pocket-radio-controller-expresslrs-elrs-2-4ghz-charcoal-mode-2 | yes (reused) | yes | $76.99 | 76.99 | yes | CONFIRMED |
| concept-a-reborn | v02 | https://www.readymaderc.com/products/details/85670-radiomaster-rp3-expresslrs-2-4ghz-nano-receiver-v2 | yes (reused) | yes | $22.83 | 23.08 | yes | PRICE-MOVED |
| concept-a-reborn | v04 | https://www.readymaderc.com/products/details/86501-tbs-m10q-gps-receiver-with-glonass | yes (reused) | partly: GPS on page; compass not seen | $19.76 | 19.76 | yes | UNCONFIRMED |
| concept-a-reborn | v05 | https://www.readymaderc.com/products/details/rmrc-digital-air-speed-sensor-pixhawk-ii-2 | yes (reused) | partly: kit on page; MS4525 name not seen | $59.99 | 59.99 | yes | UNCONFIRMED |
| concept-a-reborn | m01 | https://www.readymaderc.com/products/details/85975-emax-es3054-hv-high-voltage-17g-metal-gear-digital-servo | yes (reused) | yes: ES3054HV | $13.99 each | 13.99 | yes | CONFIRMED |
| concept-a-reborn | m02 | https://www.readymaderc.com/products/details/rmrc-10pc-pushrod-linkage-set-control-horn | yes (reused) | yes | $8.99 (10 sets per pack) | 8.99 | yes | CONFIRMED |
| concept-a-reborn | r02 | https://www.readymaderc.com/products/details/86475-carbon-fiber-tube-16mm-x-14mm-1m-long | yes (reused) | yes: 16x14 mm, 1 m | $27.46 per 1 m | 27.46 | yes (only 1 left) | CONFIRMED |
| concept-a-reborn | r08 | https://www.readymaderc.com/products/details/carbon-fiber-tube-12mm-x-10mm-1m-long | yes (reused) | yes: 12x10 mm, 1 m | $12.26 per 1 m | 12.26 | yes | CONFIRMED |
| concept-a-reborn | r07 | https://www.readymaderc.com/collections/airplanes/build-and-repair-parts/glue-and-epoxy | yes (reused) | yes: both CA items listed | $8.49 + $5.49 = $13.98 (sum) | 13.98 | yes | CONFIRMED |
| concept-a-reborn | g01 | https://www.readymaderc.com/products/details/toolkitrc-wm150-watt-meter | yes (reused) | yes | $35.31 | 35.31 | yes | CONFIRMED |

## Counts per verdict per design

| design | CONFIRMED | PRICE-MOVED | UNCONFIRMED | BLOCKED | total |
|---|---|---|---|---|---|
| concept-a | 14 | 6 | 5 | 1 | 26 |
| concept-a-reborn | 10 | 3 | 3 | 1 | 17 |

Lines not in scope (verified date outside 11-14/11-15, or unverified) are excluded, including concept-a-reborn p01, w01, v03, v06, v07, r03, r09, r10, r14, t1-t12, r15, w10, w11.
