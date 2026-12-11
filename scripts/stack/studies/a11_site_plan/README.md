# Addendum 11 T1: site plan (DS-381)

Desk study at courtyard level on unvalidated drafts. It changes no tracked board, definition or partition input;
it reads the tree and writes only `site-plan.json`. Nothing adopted; #318 HOLD.

```sh
.circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py          # write
.circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py --check  # compare
.circuit-cache/ground-solver-venv/bin/python -m unittest discover -s scripts/stack/studies/a11_site_plan -p 'test_*.py'
```

The interpreter needs `scripts/pcbgen/numerical-requirements.txt` (numpy, scipy, shapely) for the ST-03 grillage.
A full generation takes several minutes; the L07 search dominates.

| File | Role |
| --- | --- |
| `resite.py` | R5 link re-site search on the link gate (`links_gate.py`, `links.py`, `stackgeom.py`) |
| `fixings_plan.py` | Power posts, return and spreading figures, sleeve sets on the cut K (`fixings.py`, a6 mechanics) |
| `site_plan.py` | Builds the record, the list_physical counts, the FH12 source search and gate S |
| `test_site_plan.py` | Rebuilds recorded sites and figures from the tree and checks the record's invariants |

## Gate S fails: L07 returns under R6 and the sleeve set is a STOP

The other three links, all ten posts and the joint check pass. No lock row is displaced. The lock stays
byte-equal (`297300b0...`).

## L03, L08 and P-K-P-L06.01.01 have R5 sites

| Link | New site | Distance | Ratio | Newly displaced, each with a free position |
| --- | --- | --- | --- | --- |
| JL-K-JL-L03 | front extension +0.6 mm, slot unchanged | 0.6 mm | 0.8286 | none |
| JL-K-JL-L08 | slot (124.09, 109.0) to (119.99, 109.0) | 4.1 mm | 0.8285 | R8146, R8168, U8106, R8152 |
| P-K-P-L06.01.01 | slot (32.7, 239.8) to (31.5, 239.6) | 1.2166 mm | 0.8676 | R1382, RB1321 |

The search covers translations on a 0.1 mm grid, quarter turns about the connector midpoint, and front or K
extensions alone. It ranks candidates by the larger connector-centre move. Free positions follow DS-60 as
ruled by DS-88: 12 mm on the own face, then K 12 mm on the other face, then 25 mm on either face, along ST-04 rays.

## L07 has no R5 site within 20 mm

The best site is a translation of (2.8, 8.4) mm to slot (66.62, 131.61), 19.05 mm away. It still leaves the
first 4.0 mm of the front tail 0.085 mm into panel hardware J408 and J409. The brief's start points at
-12.7 and +16.1 mm meet the next jack columns.

## Sleeves: no four-sleeve set passes ST-03 and ST-08 on the cut K (STOP)

- Ruled SLV-U1 at (74, 28) has no K material. It is 24.0 mm inside the cut-out.
- Reserve SLV-R1 at (159, 38) passes ST-03: 0.932 mm movement against a 1.4 mm limit, and 338 µε against
  593 µε. It fails ST-08 because U8103 (TI_RRP0016A, JL) sits under the sleeve with no free position within
  25 mm. The tracked `fixing-sites.json` records the same result.
- The corner search covered 7529 sites on K and JL material within 30 mm of (98, 118.5), on a 0.5 mm grid
  (ASSUMED). None passes. The best site, (107, 90), still meets jack J605 and the JL-K-JL-L02 front field.
- SLV-U2, SLV-L1 and SLV-L2 pass ST-08 at their ruled sites.

## Posts pass at their target sites

- TAB-POWER P posts land on the K axis y 175 at x 142, 159, 176 and 193, 0.0 mm off axis.
- JR posts (ST-04 item 4): at the target x 227 the nearest panel courtyard is 2.774 mm, under 3.0 mm, so
  the reason holds. The posts are re-sited to 227.5, 244.5, 261.5 and 278.5.
- P-AGND2 is at (98.5, 175) and P-AGND3 at (110, 175).
- The P main return does not depend on position: 0.479 A against a 0.5 A limit.
- The spreading figure moves from 0.191 to 0.226 mΩ against a 0.5 mΩ limit. The P share moves from 0.5813 to
  0.5857 A against 1.0 A. The 1.0 A limit is registered stale under DS-362.
- The FA11 flat-link bound is 0.1674 A against 0.35 A.

## Finger access is UNSOURCED (R9)

The FH12 owner bundle and circuit-dev-resources hold only "lift with thumb or index finger". They give no
dimensioned actuator access drawing, so the check is NOT RUN. The release gate is a dimensioned drawing, or a
bench check at every FH12, before release.

## These checks are NOT RUN, or assumed

- Copper to slot edge covers K pads only. Tracks and zones are not in the unrouted obstacle model.
- The ST-03 2 mm grid does not cover the cut K outline exactly (`grid_covers_outline: false`).
- Fillet r 0.5 mm, the 20 mm limit and the 30 mm corner radius are ASSUMED.
- The KiCad oracle is not used, because the study reads the tracked boards through the existing extractors and
  changes no board file.
