# Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287, brief Revision 2, DS-289)

Status: courtyard-level check on unvalidated drafts. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft. Start commit a6609de9. Inputs: the existing stage 3 copies in
`.circuit-cache/fh12s3-*/`; `run_s3.sh` and `regen-all.sh` were not run.

`bash scripts/stack/studies/link_recheck/run.sh` runs the oracle extract (`extract.py`, KiCad 10.0.6 through
`scripts/kicad/run.sh`) and `check.py` twice, compares both runs byte for byte, and writes
`link-check-stage3.json` and `mutations.json`. It exits 1.

## STOP: 12 of 62 links fail geometry, each only against another FH12 footprint

The brief makes every other FH12 footprint an obstacle. The earlier checks read site boxes and never set one link's
connector against another's. On the placed footprints, 12 links fail the latch-margin or tail-zone term against a
neighbouring FH12. No geometric failure is against any part other than an FH12 (`summary.geometric_fails_not_against_an_fh12` is empty).
Figures (courtyard to courtyard, panel frame):

| Link | End | Term | Against (its link) | Gap |
| --- | --- | --- | --- | --- |
| P-K-P-L04.01.01.02, P-K-P-L04.02.01.01 / P-K-P-L04.02.01.02 | K | latch margin, tail zone | J703302 / J703002, J703202 (opposite entries) | 0.300 mm in y, 1.1 mm lateral overlap |
| P-K-P-L04.01.01.01 / P-K-P-L15.01.01.01 | K | latch margin, tail zone | J705802 / J702902 (opposite entries) | 0.467 mm in y |
| O-K-O5 / P-K-P-L11.01.01.01 | K | tail zone | J704402 / J702202 (opposite entries) | 5.300 mm in y |
| P-K-P-L04.01.02.01 | P | tail zone | J702901 (P-K-P-L04.01.01.01, same entry) | 9.567 mm in y |
| P-K-P-L07 / P-K-P-L08 | P and K | latch margin (short ends) | J704001 / J703901, J704002 / J703902 | 0.414 mm in x |
| P-K-P-L06.03.01 / P-K-P-L10.02 | P and K | latch margin (short ends) | J704301 / J703801, J704302 / J703802 | 0.400 mm in x |
| P-K-P-L08 / P-K-P-L11.01.01.01 | P | latch margin (short ends) | J704401 / J704001 | 0.011 mm in x |

Limits: latch margin 1.0 mm; nothing in the K tail zone (10 mm from the cable-side edge); on a front board only
leads trimmed to 1.0 mm or less. No part, site or slot was moved. The ruling is the design authority's.

## Nets pass on 62 of 62 links, and the earlier net-only failures are cleared

1,212 positions equal the allocation candidate, with 0 differences. Front pad p meets K pad n + 1 − p on every link.
Every spare is AGND at both ends. Every board pad net equals the variant netlist. No contact pad is without a net.
All 26 pass-through nets are on connector pads only on the board they pass, and each is continuous end to end:
- 8 JL-to-P nets through K;
- 18 EL nets through P.

Earlier net-only failures, now cleared:
- P links P-K-P-L01.01.02, P-K-P-L01.02.01 and P-K-P-L03.01 (the EL pass-through);
- JL-P link JL-P-K-JL-L01.

## Footprints sit on their site boxes: 0.000 mm and 0 degrees on all 124 ends

All 124 FH12 footprints are on B.Cu. Each cable entry is read from the pads and equals the record direction.

## Cable, mating and slot pass on every link

| Item | Result |
| --- | --- |
| Loop | minimum 2.06 mm (P-K-P-L04.01.01.01, .01.02, .02.01: 47.94 mm needed of 50 mm) |
| Fold | none |
| Tail offset | 0.000 mm |
| L07/L08 need | 37.34 to 41.84 mm, all within 48 mm |
| Cable part and circuits | match on every link |
| Slots | clear of K parts on both faces |
| Mating gap for the 2.0 mm body | front side 13.0 (O), 17.0 (P) and 19.0 mm (JL, JR); K rear side 7.8 mm |

Open-actuator height is NOT ESTABLISHED and is not judged.

Parts under the cable path: 118 parts, all class E, so there is no height figure and no tallest part.

## 157 goal misses are listed, none with a known height over 2.0 mm

`goals` in the record lists each with link, part and height basis:
- 120 class E and 32 class D, with no figure;
- 5 class A, at 0.8 mm.

These are goals, not a gate.

## 248 mounting pads all carry an `unconnected-(…)` net

They are outside this check, for the routing briefs to rule on.

## Inputs unchanged; two runs byte-identical; 4 of 4 mutations fail

- Durable copy: all 175 entries of `boards.sha256` match, with no unlisted file.
- Every input hash is equal before and after the run, including the lock (297300b0…8dbe8) and link-gate.json (793b7f19…54c9d).
- First recorded here: the hashes of the variant netlists, the master netlist, `link-gate-variant.json` and the DS-269 re-site record (`inputs` in the record).

Each mutation is judged against the unmutated run, by a new STOP or a row that turns false. All four fail:
- a pad net swap;
- a 0.1 mm footprint move;
- a spare set to +12V;
- a broken pass-through.

## NOT RUN

- Physical cable fit, bend and latch access on a first article.
- Physical contact numbering. The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.
- Open-actuator height.
- Routing, zone refill and the DRC of routed copper.
- The EL-to-P joint parts and the SUB toggle circuit.
- Rail current and voltage drop across the links.
