# JR pilot 2 (brief Revision 2, DS-307): STOP at stage 2, inverting nodes (M2)

Unvalidated draft study of the JR board (`mnta-osc-jack-right`, mounting pads on AGND) under
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot2-routing-brief-20261201.md` Revision 2 (commit
6c9fb3e9) and its review (ac040783). Nothing here is adopted, validated or ready for fabrication. Every limit marked
ASSUMED in the brief stays ASSUMED. No part was moved; the placement lock is byte-equal.

The run stopped at stage 2, class 4. The brief's STOP reads: "An inverting node cannot be completed under rungs 1 to 3.
List every pad with its distance and face." `stop.json` holds that list.

## Stage 0 passed with the coordinator's ruling on the 14 base DRC items (3c2654cf)

`stage0.json`. The base copy, the K copy, router flags, class vias (Default 0.6/0.3 mm, Rails and Ground 0.7/0.3 mm) and
16 regions matched the brief. Base counts: 3,526 SMD pins, 118 FH12 link contacts, 2,810 native open edges.

The base DRC had 14 error items: `items_not_allowed`, J701701/J701901/J701801 against BCu-31/19/1. The coordinator
ruled that "DRC error items 0" in stage 0 item 1 means these 14 known items and nothing else. That ruling is in
`stage0.json` at `item1_base.coordinator_ruling`. Stage 1 was the gate.

Pilot 1's open edges: 827 of 1,007 (82.1 %) have an end within 2 mm of an IC pad. The DS-299 neck-down trigger is met.

## Stage 1 cleared all 14 items: 0 errors, 0 parity, replay byte-identical (258a4f6a)

`prep.json`. 2,810 native open edges, 645 open nets.

## Stage 2 completed classes 1, 2, 3 and 5; class 4 left 9 of 56 nodes open

`critical.json` holds every track and via of the five classes with UUID, geometry and class, plus each class's scope
check, the DRC after each class, the −12V In3.Cu islands, and the comparison with pilot 1. After every class the DRC
showed 0 error-severity items and 0 parity items.

| Class | Result |
| --- | --- |
| 1 FH12 escapes | 280 of 280 lands. 118 of 118 link stub-end vias. Minimum axial stagger 0.25 mm over 66 adjacent pairs |
| 2 Bypass M1 | 194 of 194 |
| 3 Rails | complete. 29 stacked pairs listed as placement requests. Via in the pad only at TP990013/15/17. One −12V In3.Cu island |
| 4 Inverting nodes M2 | **47 of 56 nodes complete.** 9 nodes have 16 pads open. Rungs tried per pad: 66 rung 1, 11 rung 2, 79 rung 3 |
| 5 Jack and pot M3 | 5 of 5 |

### Changed-term implementation choices are listed

- **Stub-end vias.** Each signal stub gets its via in its own lane: 0 to 4.0 mm beyond the stub end, lateral offset
  up to ±0.25 mm. If that fails: the nearest legal site within 2.5 mm, then one bend within 4.0 mm, then the grid router
  in plane-fanout mode. A land with no site re-escapes inward. The whole class re-runs, at most three times, with the
  failed lands escaping inward first. Forced inward: J701301.7, J701301.13, J701501.11, J701701.31, J701701.33,
  J701901.3.
- **Bend direction.** A signal between two AGND lands bends away from the one AGND land that has no straight outward
  escape. It does not bend at all when neither AGND land has one.
- **AGND join.** An AGND land with no escape of its own is joined by track, after a straight run of at least 0.5 mm, to
  an AGND escape via or track nearby. This applied once: J701701.34.
- **M1 corridor.** C8331.1 sits over J701601's land row. Stub-end vias kept a corridor clear for its plane via; the via
  landed at (287.05, 124.70) mm.
- **M2 margin.** M2 checks add 0.01 mm to every clearance. Shapely's buffered circles sit up to 0.006 mm inside the
  true arc, and a first run reached 0.1967 mm against 0.20 mm.

### Classes 2 and 5 differ from pilot 1, and the causes are traced

- **Class 2 (M1).** Two −12V plane vias moved, 2 items each, 4 in total:
  - C8331, through the corridor above;
  - one from (394.25, 96.5) to (394.25, 96.9) mm. J701301.7's forced-inward via at (394.10, 95.95) blocks the old site.
- **Class 5 (M3).** 22 items appear only in pilot 2 and 12 only in pilot 1; 5 are common. The paths follow the
  different M2 copper.
- **Classes 1 and 3.** These differ by their changed terms. `against_pilot1` lists each difference by net family and
  kind.

## STOP: 9 inverting nodes cannot be completed under rungs 1 to 3

`stop.json` lists every pad of the 9 open nodes with distance and face. For each open pad, `s2_m2diag.py` asked the
unchanged grid router for any path from pad to pin. The search allowed F.Cu, In2.Cu, In3.Cu and B.Cu and any number of
vias, with the rail plan-view keep-outs:

- **9 open pads have no path at all on this board.** These are enclosed:
  - D4120.1 (U4148.6), which is also stacked under U8402.11;
  - D7211.1 (U7209.6);
  - D7214.2 and D7216.1 (U7209.9);
  - R7326.2 and R7325.2 (U7306.9). R7326.2 is the brief's stacked pair, U7309.4 over it;
  - R7425.2 (U7406.9);
  - D8430.1 and D8428.2 (U8418.6).
- **7 open pads connect only outside rung 3.** These paths need 3 or 4 vias or two inner layers:
  - D7204.2, R7230.1 and D7206.1 (U7209.2);
  - D7609.2 and R7631.1 (U7609.6);
  - D8432.2 and D8434.1 (U8418.9).

Every stage 2 item is placed in the brief's class order: escapes, M1, then rails before M2. The 3,806 Rails segments
include +5V on In2.Cu/In3.Cu (774 mm) and the local references at 0.2 mm (1,625 mm). They come before M2 and take most
inner-layer room.

Two −12V In3.Cu islands appeared after class 4 and hold −12V items: 21.5 mm² and 2.9 mm², near (304–308, 94–107) mm.
They were not joined because the run stopped first.

## NOT RUN, with reasons

- **Stopped by the STOP above:**
  - the −12V island joins after class 4;
  - the stage 2 replay;
  - stage 2b (pre-fan);
  - branch B;
  - branch A;
  - the result board, pictures, Method figures, the durable copy and its hash list.
- **Outside the pilot under the brief:**
  - the fabricator's review;
  - the 0.20 mm mask web at the FH12 lands;
  - solder bridging.
- **Not covered by these checks:** electrical, thermal and signal-integrity behaviour of any copper here.

## Which method the JL, K, P and EL briefs should use: not decided, because the run stopped before either branch

Neither branch ran, so this pilot cannot compare them. The neck-down trigger (DS-299) is met.

Stage 2 points to two inputs for those briefs:

1. Rails, as class 3, fill the inner layers before M2.
2. Rung 3 allows one via pair on one inner layer, and that is not enough for nodes spread over 20 to 35 mm.

The design authority decides on the placement requests in `stop.json` and `critical.json` (M2 pads over 10 mm; the 29
stacked rail pins) and on the class order.

## Files

| File | What it holds |
| --- | --- |
| `stage0.json` | Stage 0 record |
| `prep.json` | Stage 1 record |
| `critical.json` | Stage 2 copper and records |
| `stop.json` | The STOP list |
| `s0_*` | Stage 0 scripts |
| `s1_*` | Stage 1 scripts |
| `s2_*` | Stage 2 scripts. `s2_run.sh` runs the classes; `s2_m2diag.py` is the STOP diagnostic |
