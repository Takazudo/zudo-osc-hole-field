# Addendum 11 T1: site plan (DS-381, DS-383, DS-385)

Desk study at courtyard level on unvalidated drafts. It changes no tracked board, definition or partition input;
it reads the tree and writes only `site-plan.json`. Nothing adopted; #318 HOLD.

```sh
.circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py          # write
.circuit-cache/ground-solver-venv/bin/python scripts/stack/studies/a11_site_plan/site_plan.py --check  # compare
.circuit-cache/ground-solver-venv/bin/python -m unittest discover -s scripts/stack/studies/a11_site_plan -p 'test_*.py'
```

The interpreter needs `scripts/pcbgen/numerical-requirements.txt` (numpy, scipy, shapely) for the ST-03 grillage.
A full generation takes about half an hour; the 30 mm L07 search dominates.

| File | Role |
| --- | --- |
| `resite.py` | R5 link re-site search on the link gate (`links_gate.py`, `links.py`, `stackgeom.py`) |
| `fixings_plan.py` | Power posts, return and spreading figures, sleeve sets on the cut K (`fixings.py`, a6 mechanics), U8103 region move |
| `l07_compare.py` | DS-385 comparison of the two L07 sites under the DS-339 block rule |
| `site_plan.py` | Builds the record, the list_physical counts, the FH12 source search and gate S |
| `test_site_plan.py` | Rebuilds recorded sites and figures from the tree and checks the record's invariants |

## DS-390 disqualifies the L07 plan site; L07 takes the 20.48 mm site after a T4 feasibility check

The rebind dry run of T3 found that the plan site's JL front connector [54.12, 118.81, 60.22, 144.41] meets that of
JL-P-K-JL-L01 [53.9, 125.2, 60.0, 150.8]. JL-P-K-JL-L01 gains the screen "front field on front field of
JL-K-JL-L07" at 5.88 mm. T1 had screened only L07's own rows. DS-390 corrects the record:

- R5 gains the all-links check (`resite.Gate.all_links`): a candidate that changes any other link's screens, or whose
  connector, field, tail or slot meets another link's, is disqualified before any count. The full search applies its
  contact half on every row (`all_links_contacts`); both halves run on the chosen sites.
- The L07 row carries `ds390`: the plan site disqualified, and the ruled 20.48 mm site (64.42, 131.61, -x) with two
  open-finding rows, tail over J408 and tail over J409 at 0.045 mm each, "pad measurement pending (T4, oracle, real
  pad copper)". It is subject to the scratch JL feasibility check that starts T4.
- `chosen_site`, `T5_reseat` and `T4_front_parts` describe the disqualified plan site and stay as history.
- L03, L08 and P-K-P-L06.01.01 pass the all-links check at their sites (`ds390_all_links`).

`site_plan.py --correct` applied the correction once to the T1 snapshot, on the link-gate record T1 screened on.

## Gate S passes with two named deferrals

1. The L07 pad-copper measurement against J408 and J409 is deferred to T4 (DS-383).
2. The displaced K parts at the L07 site are deferred to the T5 re-seat under K1 (DS-385).

The sleeve set (SLV-R1 with U8103 moved in T4), the other three links, all ten posts and the joint check pass.
No lock row is displaced, and the lock stays byte-equal (`297300b0...`). The tightest margin is the L07 K
field: 0.31 mm against the 0.3 mm rule.

## L03, L08 and P-K-P-L06.01.01 have R5 sites

| Link | New site | Distance | Ratio | Newly displaced, each with a free position |
| --- | --- | --- | --- | --- |
| JL-K-JL-L03 | front extension +0.6 mm, slot unchanged | 0.6 mm | 0.8286 | none |
| JL-K-JL-L08 | slot (124.09, 109.0) to (119.99, 109.0) | 4.1 mm | 0.8285 | R8146, R8168, U8106, R8152 |
| P-K-P-L06.01.01 | slot (32.7, 239.8) to (31.5, 239.6) | 1.2166 mm | 0.8676 | R1382, RB1321 |

The search covers translations on a 0.1 mm grid, quarter turns about the connector midpoint, and front or K
extensions alone. It ranks candidates by the larger connector-centre move. Free positions follow DS-60 as
ruled by DS-88: 12 mm on the own face, then K 12 mm on the other face, then 25 mm on either face, along ST-04 rays.

## L07 has no R5 site within 30 mm; the DS-383 plan site is pending T4

The search was rerun to 30 mm (ASSUMED, DS-383 (1)) over all 610,652 candidates, with no cap on full rows. Of
these, 8,572 candidates between 20.53 and 30 mm pass every gate screen, and each one fails R5 because a
displaced part has no free position.

- The 30 mm search ends at 20.48 mm, slot (64.42, 131.61), with a 0.045 mm overlap on J408 and J409.
- As DS-383 directs, the plan site is the T1 best: a translation of (2.8, 8.4) mm to slot (66.62, 131.61),
  direction +x, 19.05 mm away. Its status is "pending T4 oracle pad-copper measurement vs J408/J409 (DS-383)".
- At the plan site, gate check 4 is 0.8286 and the K field margin is 0.31 mm. No tail trim or reshape.

## The plan site wins the DS-385 comparison, 2 parts to 8

Each site's displaced parts were searched under the DS-339 block rule:

- each part seats in its own instance region on either face, or in the unassigned area if it has no instance;
- an IC moves with its bypass capacitors as one group;
- a lone bypass capacitor stays within 3.0 mm of its IC, on the same face;
- the obstacle model is the gate's, the grid is 0.5 mm (ASSUMED), and a face change does not mirror the box
  (ASSUMED).

| Site | Displaced | No DS-339 position |
| --- | --- | --- |
| Plan, 19.05 mm, +x, slot (66.62, 131.61), 0.085 mm | 16 | 2: K C2125, C2241 |
| 20.48 mm, −x, slot (64.42, 131.61), 0.045 mm | 23 | 8: JL U109, U3201, U3202, C118, C3204, C3206, C3207; K C2125 |

The plan site keeps the DS-383 T4 status. Its displaced JL part, D3201, goes to T4. Its 15 displaced K parts
form the T5 re-seat list:

- U2115 moves with C2143 and C2144 within F1.
- U2210 moves with C2233 and C2234 within F2.
- The K1 rule is target 0 with at most 3 named unseated. Under the block rule, C2125 and C2241 have no position
  yet.

The free-position search tests the other links' fields once per part and the candidate's own fields per
candidate. A unit test shows this matches the direct search exactly.

## Sleeves: three fail ST-03; SLV-R1 with U8103 moved in T4 passes (DS-383 (2))

ST-03 now runs on the cut K at 0.5 mm, the largest step on which every cut-outline vertex lies
(`grid_covers_outline: true`; the 2 mm grid of record does not cover y 118.5). Every set includes all 18 posts.

| Set | Movement (limit 1.4 mm) | Strain (limit 592.6 µε) | ST-08 |
| --- | --- | --- | --- |
| SLV-U2, SLV-L1, SLV-L2 | 3.160 mm at (98, 8): fails | 2269.6 µε at the cut-out corner (98, 118.5): fails | passes |
| + SLV-R1 (159, 38), U8103 in place | 0.919 mm at (4, 292) | 423.1 µε | fails: U8103 has no free position |
| + SLV-R1, U8103 moved in T4 | 0.919 mm | 423.1 µε | passes |

- U8103 sits in instance M5A (`mix5_M5A_JL`). A group translation of U8103, C8117 and C8118 on a 0.25 mm grid
  (ASSUMED) finds the nearest free spot in M5A's F.Cu region: a shift of (−49.75, −10.0) mm, 50.7 mm, to
  U8103 (109.03, 25.77). The DS-339 C1 distances stay 1.581 mm (+12V) and 1.621 mm (−12V), same face.
- The accepted set is SLV-R1, SLV-U2, SLV-L1 and SLV-L2. SLV-U1 is retired because of the DS-256 cut-out.
  The U8103 move is a T4 action; T1 changes no board.
- The corner strain is a re-entrant-corner peak on a grillage, so it grows as the mesh gets finer.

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
- Fillet r 0.5 mm, the 20 mm limit, the 30 mm L07 limit (DS-383) and the 0.25 mm region grid are ASSUMED.
- The KiCad oracle is not used, because the study reads the tracked boards through the existing extractors and
  changes no board file.
