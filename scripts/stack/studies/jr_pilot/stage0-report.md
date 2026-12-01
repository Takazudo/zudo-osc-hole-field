# JR pilot stage 0 (brief Revision 2, DS-298): no STOP; probe 10 clean, but the DSN turns the 44 neck-down areas into full keep-outs

2026-12-01. Stage 0 only, items 1 to 10, on scratch copies of an unvalidated draft. Limits ASSUMED. Nothing is adopted
and #318 stays HOLD. Stage 1 is not started; it waits for the focused recheck of B1 to B5. The router was not run.

- Start commit: `b5879613`. `regen-all.sh` exited 0 with no tracked change, so there is no regeneration commit.
- `pnpm circuit:check`: PASS before and after.
- Oracle: KiCad 10.0.6 through `scripts/kicad/run.sh`. Heavy steps ran under the heavy-run guard.
- Record: `stage0.json`. `run_s0.sh b5879613` rebuilds it from the rule copy. A second full run gave a file equal except
  for the raw hashes of the dated DRC reports, whose undated hashes are equal.

## Inputs match their pins

| Pin | Found |
| --- | --- |
| Stage 3 copies | `boards.sha256` (`21db265f…`), 175/175 OK |
| Rule copies | `fh12s3r-boards.sha256` (`bba71fee…`), 178/178 OK, byte-equal to the durable list |
| JR board | `482024a5…` in both copies |
| Netlist / allocation | `045508fa…` / `8c1bee03…` |
| Lock | `297300b0…5b88dbe8`, unchanged |

The worktree's `.circuit-cache` already held the copies, so nothing was seeded from the mount. Every probe worked
on `.circuit-cache/jr-pilot-s0/`, reseeded from `fh12s3r-osc-jack-right/` before each variant. `git status` shows
changes only under `scripts/stack/studies/jr_pilot/`.

## 1. Copper is empty and 5 pours exist; the native ratsnest has 2,796 edges as stored and 1,711 after refill

- Copper: 0 tracks, 0 arcs and 0 vias.
- The 5 pours keep stable UUIDs: `agnd_surface` F.Cu `3515faff…` and B.Cu `6a3b9d7d…`, `agnd_plane` In1.Cu `40bf557d…`,
  `-12V_plane` In3.Cu `ca6cdc49…` and `+12V_plane` In4.Cu `b7143357…`.
- The stored copy is unfilled. Its complete native ratsnest has 2,796 edges on 645 nets: AGND 1,088, +12V 245, −12V 237
  and +5V 59.
- After `route_kicad.py prepare` refills the zones, the ratsnest has 1,711 edges on 645 nets. DRC lists 499 items,
  a capped floor.

## 2. Classes match the definition; all six copper layers are type signal

- The copy's `.kicad_pro` matches the definition: Default 0.2/0.2, Rails 0.4/0.25 (+12V, −12V, +5V) and Ground 0.5/0.25
  (AGND).
- The net-class patterns match, and the minimum track width is 0.1 mm in both.
- On the board, Rails holds the 3 rails, Ground holds AGND, and the other 794 nets are Default.
- Stackup roles:
  - F.Cu and B.Cu: signals with a local AGND fill.
  - In1.Cu: continuous AGND.
  - In2.Cu: inner signals.
  - In3.Cu: inner signals with the −12V fill.
  - In4.Cu: continuous +12V.
- On the copy, every copper layer is type `signal`.

## 3. Neck-down areas are stale: 18 of 44 would move and 54 of 97 ICs have none

- The 44 areas match the 44 ICs of `design/partition/neckdown-areas.json` by stable UUID. Each spans F.Cu, In2.Cu,
  In3.Cu and B.Cu.
- Today 33 areas contain an IC pad field, covering 43 of the 97 IC footprints.
- 11 areas cover no IC row: U4548, U7208, U7209, U7308, U7409, U4348, U7207, U8414, U8314, U7307 and U4646.
- 54 ICs have no area, 38 on B and 16 on F: 29 RRP0016A, 14 SOIC-14, 10 SOIC-8 and 1 TSSOP-14.
- The default mode would redraw all 44 areas with the same UUIDs; 18 of them change geometry.
- It would also rewrite `.kicad_dru` with the neck-down text only, dropping the DS-290 comment, rule 1 and rule 2.
- Of the neck-down lines it writes, only the comment line differs from the copy, because the reason text changed. The
  two rule lines are byte-equal.
- A `--select`-equivalent list was computed read-only. It uses ICs with a pad on an open Default net; the tool itself
  was not run because it writes `design/`.
  - It gives 97 ICs: 56 added, and U4347, U4348 and U8318 dropped.
  - This is reported only.

## 4. Five pours as the definition says; all 0.25 mm, priority 0, full pad connection

- `agnd_plane` In1.Cu (AGND), `+12V_plane` In4.Cu (+12V), `-12V_plane` In3.Cu (−12V), and the `agnd_surface` fills on
  F.Cu and B.Cu (AGND).
- Each covers the full outline, with a minimum thickness of 0.15 mm and islands always removed.
- There are 154 rule areas: the 106 definition keep-outs split by layer into 110 zones, plus the 44 neck-down areas.
- After refill, DRC warns of isolated copper in `+12V_plane` (In4.Cu) and `-12V_plane` (In3.Cu).

## 5. The trim removes 53.55 mm² against the native courtyard, and 92 mm² of free rear area fits one rectangle

- 43 `future-output-protection-BCu-*` areas, 494.28 mm² in total. Each forbids tracks, vias, pads, zone fills and
  footprints.
- BCu-1, -7, -13, -19, -25 and -31 are 28.49 mm² each.

| Keep-out | FH12 | Overlap, native courtyard (line centre) | Overlap, box grown by 0.025 mm half line | Left after trim |
| --- | --- | --- | --- | --- |
| BCu-19 | J701901 | 21.67 mm² | 21.77 mm² | 6.82 mm², one piece |
| BCu-31 | J701701 | 17.66 mm² | 17.88 mm² | 10.83 mm², one piece |
| BCu-1 | J701801 | 14.23 mm² | 14.32 mm² | 14.26 mm², one piece |
| Sum | | **53.55 mm²** | **53.97 mm²** (brief figure) | |

The brief's figures use the courtyard's outer line edge. The probe trims by KiCad's own courtyard polygon, the line
centre. The recheck should say which one "exactly the FH12 courtyards" means; the difference is 0.42 mm².

- No other keep-out overlaps a B.CrtYd courtyard.
- Free rear area is 1,471.6 mm² in 8 pieces. Basis: B.Cu inside `[177.5, 143, 310, 161]` (panel frame), less every
  B.CrtYd courtyard, every pad with B.Cu copper and every remaining B.Cu keep-out, with zero margin.
- Candidate replacement rectangles, panel frame, 0.1 mm grid:

| Rectangle | Area |
| --- | --- |
| [202.6, 146.9, 217.4, 153.1] | 91.76 mm² |
| [219.6, 146.9, 234.4, 153.1] | 91.76 mm² |
| [253.6, 146.9, 268.4, 153.1] | 91.76 mm² |
| [270.6, 146.9, 285.4, 153.1] | 91.76 mm² |
| [179.7, 143, 183.4, 161] | 66.6 mm² |
| [185.6, 143, 189.3, 161] | 66.6 mm² |
| [247.7, 143, 251.4, 161] | 66.6 mm² |
| [287.6, 143, 291.3, 161] | 66.6 mm² |

The first rectangle alone covers the 54 mm² debit.

## 6. Seven FH12-40S on B.Cu match the allocation; AGND lands 20 to 28; 14 mounting pads unconnected

| Ref | Link | Signal lands | AGND lands |
| --- | --- | --- | --- |
| J701301 | L01 | 20 | 20 |
| J701401 | L02 | 20 | 20 |
| J701501 | L03 | 16 | 24 |
| J701601 | L04 | 12 | 28 |
| J701701 | L05 | 18 | 22 |
| J701801 | L06 | 20 | 20 |
| J701901 | L07 | 12 | 28 |

- 118 signal lands in total. Every land matches the allocation, with 0 mismatches; unused positions are AGND.
- The 14 MP1/MP2 pads carry `unconnected-(J7xxxxx-MOUNT-PadMPn)` nets.
- None of the seven is locked.
- Owner bundle `component-hirose-fh12-0-5sh`: MP1 and MP2 are `metal_fitting`, net `UNASSIGNED`. No record forbids
  AGND.

## 7. Critical nets: 118 link, 3 rails plus 16 local references, 194 bypass pairs, 56 inverting nodes, 5 jack nets

- **Link nets:** 118 distinct nets on the 118 signal lands. Producer: the FH12 land nets on the copy, checked against
  the allocation.
- **Rails:** +12V, −12V and +5V.
- **Local reference nets:** 16 `/…/REF5` and `/…/REFN5` nets (A01 to A06, M4A, M4B), all Default class. They are
  listed apart.
- **Bypass pairs (M1):** 194 pairs (97 on +12V, 97 on −12V). Producer: `front_replace/metrics.py`, M1 set.
  - 190 are on the same face.
  - 4 are on opposite faces: C4675–U4647 at 1.06 mm, C6117–U6105 at 0.03 mm, C6118–U6105 at 0.03 mm and C7309–U7302
    at 0.25 mm.
- **Inverting nodes (M2):** 56 nodes, 44 with 3 other pads and 12 with 2. Producer: `metrics.py`, M2 set.
  - 46 amplifiers are on B and 10 on F.
  - 40 node pads sit on the face opposite their amplifier.
- **Jack nets (M3):** 5 nets, by `metrics.py` M3 at 10 mm: /A05/OUT_TIP, /N1/PINK_TIP, /N1/WHITE_TIP, /E3/ENV_TIP and
  /E4/BIP_TIP.
  - JR has 80 jacks and 80 jack signal nets.
  - JR has no potentiometer.
- The union of all critical nets is 182.

## 8. All 22 fixed pads on critical nets stay reachable

- The 22 pads are 5 jack tips (PTH), 14 locked F.Cu LED pads and 3 locked B.Cu load-wire terminals (+12V, −12V, +5V).
- No keep-out blocks any of their layers.
- After stage 1 the jack tips keep F.Cu, In2.Cu, In3.Cu and B.Cu open.
- 8 LED pads, on D1103, D1104, D1105 and D1503, touch a neck-down area. See the next section.

## 9. Yes: the DSN carries In1/In4 wire keep-outs from the rule areas; the power type adds only `(type power)`

- **Variant a** (trim plus the two rule areas, layers left signal): the exported DSN holds one `wire_keepout` on In1.Cu
  and one on In4.Cu.
  - Each covers the full outline, [277.5, 70, 414, 214] in the board frame.
  - All six layers stay `(type signal)`.
  - The baseline export without the areas has no In1/In4 keep-out.
- **Variant b** (as a, with In1.Cu and In4.Cu set to `power`): the DSN declares both layers `(type power)`.
  - It keeps the planes, AGND on In1 and +12V on In4, and the same two wire keep-outs.
  - Every other line equals variant a, apart from the DSN header path.
  - How Freerouting treats a power layer is NOT RUN.
- Stage 1 step 5 therefore needs no layer-type change.

**Finding for the recheck (not a brief STOP): the DSN turns every neck-down rule area into a full keep-out.**
KiCad's Specctra export writes a rule area that disallows nothing as `(keepout …)`, which blocks wires and vias.

- The 44 neck-down areas become 176 full keep-outs on F.Cu, In2.Cu, In3.Cu and B.Cu.
- Their union is 4,839 mm².
- It contains the centres of 1,454 pads of 370 footprints on 448 nets. 411 of those nets are open, with 1,335 of the
  1,711 native open edges.
- 157 FH12 land pads touch an area, on J701301, J701501, J701601, J701701 and J701901.
- Freerouting's behaviour at pads inside a keep-out is NOT RUN. If it cannot enter them, stage 3 would leave most open
  edges unrouted.
- This bears on B3 and on stage 1 step 3, as does the stale-area result in item 3.

## 10. The prepared DRC on the trimmed copy has 0 parity items and 0 error-severity items

The probe ran `route.py`'s own sequence: `project_settings()` (no change), `route_kicad.py prepare`, then
`route.drc()` (`kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all`).

| Variant | Parity | Errors | Warnings | Router would start |
| --- | --- | --- | --- | --- |
| 0, no edits | 0 | 14 `items_not_allowed` (3 footprints, 11 pads at J701701, J701801, J701901) | 464 | no |
| a, trim and areas | 0 | 0 | 464 | yes |
| b, as a, power layers | 0 | 0 | 464 | yes |

- The 464 warnings are the same in every variant: `silk_overlap` 199, `silk_over_copper` 199, `text_height` 59,
  `silk_edge_clearance` 5 and `isolated_copper` 2.
- After the zero-margin trim, no item names the three FH12. A courtyard that only touches a trimmed area reports nothing
  in KiCad 10.0.6, so the N2 case does not arise.
- The mounting pads give no parity item while they keep their `unconnected-(…)` nets.

## NOT RUN

| Check | Reason |
| --- | --- |
| Freerouting and every step of stages 1 to 3 | Stage 0 only |
| Freerouting behaviour on a `power` layer and at pads inside a DSN keep-out | Needs a router run |
| `neckdown_areas.py`, default mode or `--select` | Stage 0 makes no candidate edits, and `--select` writes `design/`; both results were computed read-only |
| Electrical, plane and stitching, fabricator and physical-fit checks | Outside stage 0 |
