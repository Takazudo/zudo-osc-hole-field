# JR pilot 2 (brief Revision 3, DS-309): stages 2 and 2b done; classes 1, 2 and 6 complete, classes 3, 4 and 5 not

Unvalidated draft study of the JR board (`mnta-osc-jack-right`, mounting pads on AGND) under
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot2-routing-brief-20261201.md` Revision 3 (commit
84753730, the start commit of this revision). Nothing here is adopted, validated or ready for fabrication. Every limit
marked ASSUMED in the brief stays ASSUMED. No part was moved; the placement lock is byte-equal.

## Resume passed: inputs and the stage 1 board equal their records

`resume.json` (`s2_resume.sh`). The base and K copies match the durable hash list. The netlist, exported again through
the oracle from the stage 0 path, equals `stage0.json` without its date line. The stage 1 board equals `prep.json`
(aaea92b8…). The Revision 2 run's records are kept as `critical-rev2.json` and `stop-rev2.json`.

## Stage 0 passed with the coordinator's ruling on the 14 base DRC items (3c2654cf)

`stage0.json`. Base counts: 3,526 SMD pins, 118 FH12 link contacts, 2,810 native open edges. The 14 base
`items_not_allowed` items (J701701/J701901/J701801 against BCu-31/19/1) are the coordinator's ruling in
`item1_base.coordinator_ruling`. Pilot 1's open edges: 827 of 1,007 (82.1 %) end within 2 mm of an IC pad, so the
DS-299 neck-down trigger is met (recorded only).

## Stage 1 cleared all 14 items: 0 errors, 0 parity, replay byte-identical (258a4f6a)

`prep.json`. 2,810 native open edges, 645 open nets.

## Stage 2: DRC 0 errors and 0 parity after every class; replay byte-identical

`critical.json` holds the 6,573 tracks and vias of the classes with UUID, geometry and class, each class's scope
check and record, the DRC after each class (and after the −12V join), the −12V In3.Cu islands, and the comparisons.
The replay on `.circuit-cache/jr-pilot2-r2/` gave a byte-identical board, `critical.json` and every proposal.

| Class | Result |
| --- | --- |
| 1 FH12 escapes | 280 of 280 lands; 118 of 118 link stub-end vias |
| 2 Bypass M1 | 194 of 194 |
| 3 Rail taps | **incomplete**: 906 taps (+12V 49, −12V 44, AGND 813); 34 pins stacked over node pads deferred to class 5; 5 AGND pins with no site: U7506.10, TP990019.1, U5203.9, TP990023.1, TP990021.1. Via in the pad at TP990013 and TP990015 |
| 4 Inverting nodes M2 | **49 of 56 nodes.** Pads by rung: 65 rung 1, 11 rung 2, 69 rung 3, 0 rung 4. 11 pads reached rung 4 and stayed open |
| 5 Rail distribution | **incomplete**: 31 of 34 deferred taps placed, 3 AGND taps open (islands AGND-134, AGND-206, AGND-251; cause: no path), references X2235AA409133311006A2 and X2D597327EED2D1A7509E open (2 edges each), +5V complete. 3 crossings over node copper on another layer at 67.6, 90 and 90 degrees. Via in the pad at TP990017 |
| 6 Jack and pot M3 | 5 of 5 |

An incomplete class 3 to 6 fails its row and the run continues (brief). Native open edges fell from 2,810 to 2,049
over the six classes (board as saved; 1,006 after a refill).

### Inverting nodes left open: 7, with 11 pads that no path reaches

The any-path diagnostic (`s2_m2diag.py`, F.Cu, In2.Cu, In3.Cu and B.Cu, any number of vias, rail plan keep-outs) finds
no path for any of the 11 pads. These are placement requests, with distance from the pin:

- U4148.6: D4120.1 (10.19 mm);
- U7206.9: R7225.2 (33.09 mm);
- U7306.9: R7325.2 (7.74 mm);
- U7309.9: R7332.1 (7.33 mm), D7314.2 (11.19 mm);
- U7406.13: R7429.2 (4.03 mm), C7406.2 (4.31 mm);
- U7406.9: R7425.2 (25.56 mm);
- U8418.6: R8486.1 (4.07 mm), D8430.1 (20.40 mm), D8428.2 (29.00 mm).

`critical.json` lists 30 placement requests for M2 (rung 4 pads and pads over 10 mm) and 63 stacked pairs.

### −12V In3.Cu islands: 3 appeared after class 5 and all 3 are joined by via pairs

After classes 3 and 4 the fill was one island. After class 5 three islands held −12V vias (121.5, 86.2 and 57.2 mm²).
No In3.Cu track reached the main fill within 8 mm, so each was joined by a via pair: a 0.4 mm track on B.Cu or In2.Cu
(3.5 to 9.6 mm) to a new 0.7 mm −12V via inside the main fill. The island check now uses the native connectivity: an
island is joined when its −12V items share a cluster with the main fill.

### Classes 1 and 2 equal the Revision 2 run; class 2 differs from pilot 1 only by the two traced via moves

- `against_rev2_run`: escapes 596 of 596 common, M1 641 of 641 common, 0 differences.
- `against_pilot1`, M1: 637 common, 4 only here and 4 only in pilot 1, all −12V: the C8331 corridor via and the via
  moved from (394.25, 96.5) to (394.25, 96.9) mm, 2 items each.
- Escapes, M2 and M3 differ by their changed terms and the new class order; `against_pilot1` lists them by net family.

### Implementation choices for the Revision 3 terms

- **Rail taps.** A pin's stub and class via: the nearest legal site within 3 mm, then 6 mm, then a grid plane fanout on
  the pad face. FH12 mounting pads are AGND pins and get taps. Clearance margin +0.01 mm (as M2).
- **Rung 4.** The unchanged grid router on F.Cu, In2.Cu, In3.Cu and B.Cu, window 40 mm, at most 4 vias, 6M expansions.
- **Distribution.** Pass 1 keeps clear of node copper in plan view except inside the rail pad area grown by 0.25 mm
  (+12V, −12V, AGND). Pass 2, up to 3 rounds, admits a crossing only on another layer at 60 to 90 degrees.
- **−12V join.** An In3.Cu track to 0.5 mm inside the main fill within 8 mm, else a via pair within 10 mm.

## Stage 2b pre-fanned 949 of 1,395 pins; DRC 0 and 0; stage 2 copper unchanged; replay byte-identical

`prefan.json` (`s2b_run.sh`, `s2b_prefan.py`, `s2b_publish.py`). The set is every SMD pad at an end of an edge of the
complete native ratsnest (after a refill) that touches no track or via: 1,395 pins. 949 got a stub and class via
within 1.0 mm (ASSUMED) of the pad edge. 446 were not placed: 445 for a via keep-out, pad or clearance, 1 for an FH12
land row. Every clearance carries the M2 margin (+0.01 mm); a first run without it gave two DRC clearance items
(0.1995 and 0.1976 mm against 0.20 mm).

The pre-fan vias cut the −12V In3.Cu fill into six islands. Two held −12V vias without a connection to the main fill
(2,123.8 and 30.9 mm²). Both were joined as after classes 3 to 5, by via pairs on In2.Cu (8.4 and 2.1 mm), and the DRC
again showed 0 and 0.

The common base (`stage2b/board-common.kicad_pcb`, a5ed2ccf…) holds the 6,573 stage 2 items unchanged, 949 pre-fan
vias and stubs and the 5 join items. It has 3,526 SMD pins and 1,003 native open edges after a refill (2,046 with the
zones as saved). The replay on `.circuit-cache/jr-pilot2-r2/` gave the same board, proposals and records byte for byte.

## Files

| File | What it holds |
| --- | --- |
| `stage0.json`, `prep.json`, `resume.json` | Stage 0, stage 1 and resume records |
| `critical.json` | Stage 2 copper and records (Revision 3) |
| `critical-rev2.json`, `stop-rev2.json` | The Revision 2 run's records |
| `s0_*`, `s1_*` | Stage 0 and 1 scripts |
| `s2_*` | Stage 2 scripts. `s2_run.sh` runs the classes; `s2_publish.py` writes `critical.json` |
| `prefan.json`, `s2b_*` | Stage 2b record and scripts |
