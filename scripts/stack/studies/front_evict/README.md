# DS-269 front-board eviction around the FH12 sites (DS-248 step 5)

This study works on copies under `.circuit-cache/front-evict/`. Its status:

- Every board here is an unvalidated draft, and nothing is adopted. #318 stays HOLD.
- All limits are ASSUMED.
- No file under `design/`, `boards/` or `footprints/` is written.

## Not accepted: JL and JR stop in the screen, and P clears every link failure but loses one M1 pair

The record is `result-ds269.json`, made by `result.py` from the run folder.

### The screen finds no room on JL or JR

| Board | Parts in the way | ICs | Verdict |
| --- | --- | --- | --- |
| JL | 112 | 16 | STOP: no room for links L01, L03, L05, L08 and L09 |
| JR | 76 | 17 | STOP: no room for every link, L01 to L07 |
| P | 44 | 8 | room for every evicted part |

On JL and JR, every part without room has no clear pose at all inside its move limit. `result-ds269.json` gives, for each
such part, how many candidate poses are clear of courtyards, of through-hole pads, of keep-outs and of the outline. With
the clearances set to zero, the same parts still have no room.

### P clears every link failure but fails M1

- **Link failures:** all of P's body, latch-margin, tail-zone and loop failures are cleared. The 7 net-only failures
  stay, at the limit of 7.
- **Connector shifts:** the seven P front connectors each move 1.4 mm toward the slot, which raises each loop from
  0.66 mm to 2.06 mm. The K ends do not change.
- **Moves:** 54 parts moved, against a cap of 80, in one pass. The largest move is 23.8 mm (U3403 with its block).
  No face change was made, and none is possible, because P's front face carries no SMD package.
- **Checks that pass:**
  - K is byte-equal to run 2h, and the lock file is byte-equal.
  - There are 0 courtyard overlaps, both by the box test and by native DRC.
  - There are 454 footprints before and after.
  - Schematic parity and pad-net parity both show 0 differences.
  - The ratsnest is 1.28 % longer.
  - M2 does not apply, because P has no amplifier inverting-input pads.
- **M1 fails, at 15 of 16 pairs.** C122/U102 goes from 2.30 mm to 5.31 mm:
  - U102 must leave the bodies of links L10.01.02 and L12.01.02.02.
  - Only 27 clear poses exist within 25 mm, and none leaves room for both of its decoupling capacitors.
  - No rigid translation of U102 with its capacitors is clear.
- **Copper:**
  - 157 tracks and 1 via ended on moved pads. They are removed and counted.
  - 28 tracks and 8 vias of other nets now lie under moved pads. They are counted and left in place.
  - Zones are not refilled, and DRC reports the resulting copper violations, which need re-routing.

### Both runs are byte-identical

The two runs match on 73 of 73 files, compared with `repro_compare.py`. Raw DRC reports are kept in `run.raw/`, because
KiCad names a different one of the touching items in some copper violations from run to run. The compared summaries are
equal.

### Runs 2e, 2g and 2h still reproduce

After this study, runs 2h, 2g and 2e were re-run and compared with `repro_compare.py` against copies of the earlier
outputs. They match on 97 of 97, 97 of 97 and 90 of 90 files, and their driver logs are identical. K is still
`c12c1616…`.

## Pipeline

- `run_all.sh` records the inputs (`inputs.py`, SHA-256 of each) and extracts the three boards and their rule areas
  through the oracle.
- It then builds the re-site record with the P loop shifts (`evict.py resite`) and screens all three boards
  (`evict.py screen`).
- Finally it runs `run_board.sh` for each board whose screen finds room, in the order JL, JR, P.
- `run_board.sh` steps:
  1. Copy the project.
  2. Extract the board, and run DRC with schematic parity (oracle).
  3. Evict the parts (`evict.py run`, with `placer.py`).
  4. Apply the moves and void the copper (`apply_front.py`, oracle).
  5. Extract again and run DRC again.
  6. Compute metrics (`metrics_front.py`).
  7. Run the DS-249 link check on K run 2h (`link_check_front.py`, which leaves `link_check_ds249.py` unchanged).
  8. Render the rear face.

## Not run

- Routing of the voided copper.
- Zone refill.
- ERC.
- Physical fit.
- The independent review that DS-269 calls for.
