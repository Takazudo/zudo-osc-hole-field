# Step 7 link re-check on the stage 3 boards (DS-248 step 7, DS-287, brief Revision 2, DS-289)

Status: courtyard-level check on unvalidated drafts. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every
schematic and PCB here is an unvalidated draft. Start commit a6609de9; DS-290 amendment from 6afb8a09; T3 restated by DS-291 (92ccefbc). Inputs: the existing stage 3 copies in
`.circuit-cache/fh12s3-*/`; `run_s3.sh` and `regen-all.sh` were not run.

`bash scripts/stack/studies/link_recheck/run.sh` runs the oracle extract (`extract.py`, KiCad 10.0.6 through
`scripts/kicad/run.sh`) and `check.py` twice, compares both runs byte for byte, and writes
`link-check-stage3.json` and `mutations.json`. It exits 0.

## The re-check passes: T3 holds on all three facing pairs with a 0.4 mm overall-length gap

DS-291 restates T3. Facing opposite-entry connectors pass when their overall lengths do not overlap laterally. The overall
length is catalogue column C, 8.1 mm for 8 circuits, with both connectors placed on their courtyard centres. The
three K pairs are recorded compromises (DS-291), and latch access stays on the first-article list. The actuator
length stays NOT ESTABLISHED.

| Facing pair on K | Links | Cable-side edges apart | Courtyard lateral overlap | Centre offset | Overall-length gap |
| --- | --- | --- | --- | --- | --- |
| J703002 / J703302 | P-K-P-L04.01.01.02, P-K-P-L04.02.01.02 | 0.300 mm | 1.1 mm | 8.5 mm | 0.4 mm |
| J703202 / J703302 | P-K-P-L04.02.01.01, P-K-P-L04.02.01.02 | 0.300 mm | 1.1 mm | 8.5 mm | 0.4 mm |
| J702902 / J705802 | P-K-P-L04.01.01.01, P-K-P-L15.01.01.01 | 0.467 mm | 1.1 mm | 8.5 mm | 0.4 mm |

All three are 8-circuit pairs: 8.5 − (8.1 + 8.1) / 2 = 0.4 mm. A pair whose overall lengths overlap is a STOP of the
run. Retained catalogue: `hirose/fh12/fh12-catalog-pdf-2016-11-19-lcsc-mirror.pdf`, SHA-256 `9f056f58…bac5`, p. 4
(8 circuits: A 3.5, B 7.1, C 8.1, D 4.57 mm). The drawing's dimension letters do not render in this copy, and no
dimension is named as the actuator.

## DS-294 re-run equals the 10791711 record in every row; only the input record changed

`export_twice.sh` exports the master netlist twice with the `regen.sh` command, into
`.circuit-cache/link-recheck/master-export/`. The two exports differ only in the `(date "...")` line. `ds294.py`
writes `ds294-rerun.json`.

| Item | Raw SHA-256 | Date-stripped SHA-256 |
| --- | --- | --- |
| Export a | `84eb4e30…71b23` | `1eddb7ba…7b0240` |
| Export b | `56e1657b…5f3c87` | `1eddb7ba…7b0240` |
| `master.net` used | `d8b9f8c5…178025` | `1eddb7ba…7b0240` |

- Every result row, and `mutations.json`, equals the 10791711 record. Only the raw `master.net` hash differs among the inputs.
- `check.py` now records each cache export with a time stamp twice, raw and date-stripped: `master.net` and the eight variant netlists. The date-stripped hash is the one compared.
- `git diff 10791711 HEAD -- schematic scripts/partition scripts/checks/io_partition60.py design` is empty.
- The lost copy `ce4e5f9c…` that 10791711 recorded is not comparable. It was overwritten by a later `regen-all.sh`, and no copy was kept.
- The `master.net` used is kept at `/mnt/project-files/osc-fh12-variant/master.net`.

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

Goal misses went from 157 to 127 because the DS-290 amendment took the other FH12 neighbours out of the DS-249 goal lists; T1 to T3 govern them.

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
- T3: K J703302 moved 0.5 mm laterally toward J703002, so the overall lengths overlap by 0.100 mm.

Each T mutation fails only by a new STOP of its own term. `link_check_ds249.py` is unchanged.

## Joint rule read from the P board; the stage 3 record reproduces byte for byte (DS-302)

`check.py` reads the joint mode from the P extract (`other_refs`, the references of every non-FH12 footprint):
- With a stacker footprint of `el_joint_parts/joint-pin-tables.json` (J6i02) on P, the DS-301 term applies. Each EL net through P must sit on its FH12 link pad plus exactly the one stacker pin. The pin table is hashed into the inputs, two more mutations run (9 in all), and the result carries `joint_rule`.
- With none, the original rule ("connector pads only") applies, with its row text, input list and 7 mutations. The record is unchanged, so the mode is not written into it there; the per-row `joint` text names the placeholders that have no footprint.

`ds302-repro.json` records the proof. The unchanged `run.sh` ran on the stage 3 copies in a scratch tree of the tracked files (`.circuit-cache/ds302-repro`), with the retained `master.net` (d8b9f8c5…). It reproduces `link-check-stage3.json` and `mutations.json` byte for byte in both runs. The mode read was "connector pads only".

## NOT RUN

- Physical cable fit, bend and latch access on a first article.
- Physical contact numbering. The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.
- Open-actuator height, and the actuator length (NOT ESTABLISHED; T3 is judged on the overall length, DS-291).
- Routing, zone refill and the DRC of routed copper.
- The EL-to-P joint parts and the SUB toggle circuit.
- Rail current and voltage drop across the links.
