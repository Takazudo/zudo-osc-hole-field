# Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287, brief Revision 2, DS-289)

Status: courtyard-level check on unvalidated drafts. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft. Start commit a6609de9; DS-290 amendment from 6afb8a09. Inputs: the existing stage 3 copies in
`.circuit-cache/fh12s3-*/`; `run_s3.sh` and `regen-all.sh` were not run.

`bash scripts/stack/studies/link_recheck/run.sh` runs the oracle extract (`extract.py`, KiCad 10.0.6 through
`scripts/kicad/run.sh`) and `check.py` twice, compares both runs byte for byte, and writes
`link-check-stage3.json` and `mutations.json`. It exits 1.

## STOP (DS-290 T3): the FH12 actuator length is not dimensioned in the retained catalogue

Amendment under DS-290. Between two FH12 footprints, three terms replace the DS-249 latch-margin and tail-zone terms;
every other part keeps DS-249 unchanged. With these terms, 0 links fail T1 or T2. T3 cannot be judged on three facing
pairs (five links) because the actuator length is not dimensioned, so the run STOPs as the ruling requires.

| Facing pair on K | Links | Cable-side edges apart | Courtyard lateral overlap | Centre offset |
| --- | --- | --- | --- | --- |
| J703002 / J703302 | P-K-P-L04.01.01.02, P-K-P-L04.02.01.02 | 0.300 mm | 1.1 mm | 8.5 mm |
| J703202 / J703302 | P-K-P-L04.02.01.01, P-K-P-L04.02.01.02 | 0.300 mm | 1.1 mm | 8.5 mm |
| J702902 / J705802 | P-K-P-L04.01.01.01, P-K-P-L15.01.01.01 | 0.467 mm | 1.1 mm | 8.5 mm |

All three are 8-circuit pairs. A mean actuator length up to 8.0 mm would pass, leaving 0.5 mm between the actuator ends.

What the retained catalogue shows (`hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf`, SHA-256 `9f056f58…bac5`):
- The p. 4 table prints A, B, C and D per size. For 8 circuits: A 3.5, B 7.1, C 8.1, D 4.57 mm.
- The drawing's dimension letters do not render in this copy: five text runs on p. 4 use a font that is not
  embedded. No dimension is named as the actuator.
- Only two letters are identified. A is the contact span, (n − 1) × 0.5. C is the overall length, as in the owner bundle.

Reading B as the actuator would give a 1.4 mm gap; reading C would give 0.4 mm. Neither reading is sourced.

## DS-290 terms T1 and T2 pass on every link

The cable width comes from the retained LX drawing, not from the ruling's 4.5 mm.
- Source: `lx/ffc-0.5mm-same-side/lx-ffc-0.5mm-same-side-generic-drawing-a1-2023-04-12-lcsc-mirror.pdf`, SHA-256 `1866c1e6…d62a8`.
- Row: "Total Width W: 0.5*(N+1) ±0.08". The maximum is used: 4.58 mm for 8 circuits, 7.58 for 14, 13.58 for 26 and 20.58 for 40.
- This drawing covers every cable on record: C29534, C81339, C68390, C32128 and C26618.

Results:
- **T1:** no FH12 courtyards overlap.
- **T2:** each cable corridor holds no other FH12 courtyard. The corridor is the maximum width plus 0.5 mm each side, centred on the contact row, from the cable-side edge to the slot's far edge.
  - The facing and far-corner pairs clear by 0.91 mm.
  - P-K-P-L04.01.02.01 clears J702901 by 0.077 mm.

## First-article list: five pairs, as ruled

| Board | Pair | Links | Item |
| --- | --- | --- | --- |
| K | J703002 / J703302 | P-K-P-L04.01.01.02, P-K-P-L04.02.01.02 | latch access, facing actuators (T3); courtyard gap 0.300 mm (T1) |
| K | J703202 / J703302 | P-K-P-L04.02.01.01, P-K-P-L04.02.01.02 | latch access, facing actuators (T3); courtyard gap 0.300 mm (T1) |
| K | J702902 / J705802 | P-K-P-L04.01.01.01, P-K-P-L15.01.01.01 | latch access, facing actuators (T3) |
| P | J704001 / J704401 | P-K-P-L08, P-K-P-L11.01.01.01 | courtyard gap 0.011 mm (T1) |
| P | J702901 / J703101 | P-K-P-L04.01.02.01 | cable run beside J702901, corridor clear by 0.077 mm (T2) |

Listing criterion of this study for T2 items: the corridor clears the neighbour by less than 0.5 mm. That criterion
gives exactly the ruled list. The other pairs the DS-249 terms flagged pass T1 to T3 and are not listed: the 0.414 mm
and 0.400 mm short-end pairs and the O-K-O5 far corner. They are in `fh12_terms_DS290.pairs_the_ds249_terms_flagged`.

Before the amendment, 12 links failed the DS-249 latch-margin or tail-zone term, each only against another FH12. No
part was moved.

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

## 127 goal misses are listed, none with a known height over 2.0 mm

`goals` in the record lists each with link, part and height basis:
- class D and E, with no figure;
- 5 class A, at 0.8 mm.

The amendment removed the other FH12 footprints from the DS-249 goal terms, taking the count from 157 to 127.

These are goals, not a gate.

## 248 mounting pads all carry an `unconnected-(…)` net

They are outside this check. DS-290 rules that they go to AGND with the routing briefs, as a source change in the variant; nothing is changed now.

## Inputs unchanged; two runs byte-identical; 7 of 7 mutations fail

- Durable copy: all 175 entries of `boards.sha256` match, with no unlisted file.
- Every input hash is equal before and after the run, including the lock (297300b0…8dbe8) and link-gate.json (793b7f19…54c9d).
- First recorded here: the hashes of the variant netlists, the master netlist, `link-gate-variant.json` and the DS-269 re-site record (`inputs` in the record).

Each mutation is judged against the unmutated run, by a new STOP or a row that turns false. All seven fail:
- a pad net swap;
- a 0.1 mm footprint move;
- a spare set to +12V;
- a broken pass-through;
- T1: J704401 moved 0.1 mm into J704001, so the courtyards overlap;
- T2: J702901 moved 0.2 mm into the L04.01.02.01 corridor;
- T3: hypothetical 9.0 mm actuators, which overlap at the 8.5 mm offset.

Each DS-290 mutation fails only by a new STOP of its own term. `link_check_ds249.py` is unchanged.

## NOT RUN

- Physical cable fit, bend and latch access on a first article.
- Physical contact numbering. The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.
- Open-actuator height, and the actuator length (not dimensioned in the retained catalogue; T3 STOP).
- Routing, zone refill and the DRC of routed copper.
- The EL-to-P joint parts and the SUB toggle circuit.
- Rail current and voltage drop across the links.
