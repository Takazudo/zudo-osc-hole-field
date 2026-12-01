---
name: component-samtec-tw-04-02-l-d-170-sm-p-tr
description: Use when auditing the exact Samtec TW-04-02-L-D-170-SM-P-TR 2x4 board stacker of the EL-to-P joint: identity, land, pin numbering, space option, post length and datum, rating and the coupon items.
---

# Samtec TW-04-02-L-D-170-SM-P-TR, EL-to-P joint stacker

One exact code, the stacker half of the six EL-to-P joint sites (DS-14), on the P tab F.Cu. Read `manifest.json`,
`sources.json`, `facts.json`, `coverage.json` and `pin-map.json` together.

- Every option is decoded from print DA; no `-A` or `-LC` is ordered, so the 1.22 mm holes are left out.
- The land is layout C figure 2: 1.02 mm pads on a 7.57 mm outer span with a 3.94 mm inner gap (pad 1.815 mm derived).
- Pin numbers 01, 02, 99, 100 are printed (print DA) and 01 to 03 on the layout.
- Post length: catalogue OAL 7.85 mm for lead style `-02`; print table 1 (a raster image; the rest of rev DA has a text layer) gives MAX "A" 7.85 with "B" >= 0 and
  overall pin length 9.6 mm. The post-top datum stays ASSUMED (DS-297).
- Layout C note 3 (and print DA note 2): Samtec recommends mechanical board spacers with gold or selective gold plated
  connectors; this `-L` code is selective gold. A spacer at the EL-to-P joint is NOT ESTABLISHED (DS-31 withdrew the
  standoffs); it is on the coupon and stack-mechanics list (DS-303).
- The JLCPCB line C20387359 is a listing observation only (DS-297); orderability is NOT RUN.
- CAD assets: `scripts/libgen/` (stage 2 of brief C). Not selected for publication.

## Human component reference

This record is not selected for publication; no generated page exists. Catalog: [component catalog](/docs/components/catalog/),
[cross-component rules](/docs/components/integration/).
