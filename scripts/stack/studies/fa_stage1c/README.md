# FA stage 1c: sources and tools are in, and two STOP items hold P, EL and the O boards (paused, DS-374)

Every board is an unvalidated draft, and #318 stays HOLD. No tracked `.kicad_pcb` file changed. The lock is
`297300b0…8dbe8`.

## In the tree
- **Rule list.** `design/rules/board-dru-rules.json` assigns `fh12-lands` to K, JL, JR, the P layout board
  (key `osc-control/osc-control-layout`, DS-350 (3)) and O1, O3 and O5, and `clt-socket-npth` to EL.
  `board_rules.py` accepts the `<board>/<stem>` key. All 8 rule files equal their targets apart from the two
  marker lines.
- **Pose files.** `design/partition/retained-placement/` holds K, JL, JR and P, extracted from the durable
  targets. `records/extract-record.json` has 0 common pose differences, and all fixed hardware equals the lock,
  with the SW201/SW401 exception applied.
- **Copper strip.** `design/partition/retained-copper-strip.json` and `scripts/pcbgen/strip_retained_copper.py`
  work through `sync.discard()` and come with a test.
- **Driver.** `scripts/pcbgen/apply_fa_stage1c.sh [OUT_DIR]`. Gate tools here: `extract.py` (oracle),
  `compare.py` (FA1, FA1p), `mutate.py` (FA1m) and `gates.sh` (FA4, FA1m, FA6). The last two have not run yet.

## Scratch run (`.circuit-cache/fa1c/run1`): K, JL and JR pass FA1, FA1p, FA2 and FA5
- **Strip counts:**
  - K: 86,309 tracks, 6,918 vias and 331 zones (326 neck-down, 5 pours).
  - JL: 26,302 tracks and 2,476 vias.
  - JR: 35,371 tracks and 2,578 vias.
- **K, JL, JR.**
  - The footprint set, library ids, pad nets, pad centres, angles and layers, outline and layer table equal the
    target, item for item.
  - K holds 20 definition keepout zones that the target (a run2h copy with no zones) lacks. COLLAR-K-SUP-1 is at
    the moved hole (DS-363).
  - FA2: 0 GH headers, 0 service apertures, 8 MH_K-SUP holes at their definition centres, and the target outline.
  - FA5: every locked part equals the lock.
- **Mounting pins (FA3 part).** All 164 FH12 mounting pins on K, JL, JR and O1, O3, O5 are on AGND; P holds the
  other 84.

## STOP 1: the P sync stops on SW201
`sync.py` fails with "SW201: KiCadOrientationDeg conflicts with lockfile rotation".
- The netlist carries `KiCadOrientationDeg` 180 for SW201 and SW401. That value comes from the floorplan, which
  takes it from the lock row.
- The DS-355 exception and the P target both have 0.
- Changing the source field of a locked part needs a ruling on which source carries the exception value.

## STOP 2: route 1 has no source pose for the parts it must create
On EL, the six CLT sockets J60101 to J60601 have no `FootprintOriginMm`, so sync stages them at (810..860, 60).
O1, O3 and O5 have the same problem for one FH12 each: J702001, J702101 and J702201 land at (450, 60).

The targets have:
- EL sockets at y 222, x 318.5 to 403.5;
- O1 at (114.5, 233.25);
- O3 at (150.25, 235.0), angle 90;
- O5 at (182.5, 231.25).

Seating them needs a ruling: either route 1 gets a source from the tracked sites, or these boards move to route 2.
