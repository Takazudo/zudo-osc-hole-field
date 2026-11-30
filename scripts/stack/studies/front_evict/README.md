# Front-board eviction around the FH12 sites (DS-269 and DS-270, DS-248 step 5)

This study works on copies under `.circuit-cache/front-evict/`. Its status:

- Every board here is an unvalidated draft, and nothing is adopted. #318 stays HOLD.
- All limits are ASSUMED.
- No file under `design/`, `boards/` or `footprints/` is written.

## DS-270 not accepted: 23 JL and 14 JR parts are still stuck, and no re-site within 5 mm clears their links

The record is `result-ds270.json`, made by `result270.py` from `.circuit-cache/front-evict/run270`. The stuck parts and
their links go back to the design authority. K run 2h stays fixed.

### P is the P candidate, with C122/U102 as a recorded compromise

- P is byte-equal to the DS-269 candidate.
- The C122 neighbour-shove try finds no pose within 3.0 mm of the U102 supply pad that is clear except for shoveable
  neighbours. C122/U102 therefore stays at 5.31 mm, and M1 is 15 of 16, as DS-270 (2) records.
- Every other acceptance item passes. L10 and L12 are not re-sited.
- **P's copper DRC items are voided copper, not results** (DS-282, review finding 6). The apply step voided 157 tracks
  and 1 via that ended on moved pads, and the rest of the routed copper was left for re-routing. The DRC of the copy
  therefore reports 184 clearance, 28 shorting-item, 8 hole-clearance, 45 dangling-track and 25 dangling-via items,
  and 136 unconnected items. These come from the void routed draft. They are not findings on the placement, and
  routing is NOT RUN.

### The second pass places most JL and JR parts, but not all

| Board | Moved (cap) | DS-269 placement | (a) rotation | (b) shove | (c) travel | (d) front face | Stuck |
| --- | --- | --- | --- | --- | --- | --- | --- |
| JL | 103 (200) | 64 | 0 | 4 | 0 | 11 | 23 |
| JR | 87 (140) | 37 | 0 | 8 | 0 | 5 | 14 |

The DS-269 placement column counts 57 + 5 + 2 on JL (part placement, IC alone, block translation) and 33 + 4 on JR (part
placement, IC alone).

- **IC blocks moved to the front face**, each with its bypass capacitors and each keeping M1:
  - JL: U8206 (RRP0016A).
  - JR: U4302 (RRP0016A) and U8314 (TSSOP-14).
- **Single parts moved to the front face** (the DS-269 cap of 10):
  - JL uses all 10: R125, R8167, RB2108, D2204, D8211, D2240, DH110, D3411, DH113 and DH114.
  - JR uses 3: D4515, D4517 and RB4413.
  - On JL, D8117, R8148 and R8228 have a clear front pose but no cap left.
- **Shoved neighbours:**
  - JL has 5, from 0.63 mm to 3.11 mm.
  - JR has 11, from 0.08 mm to 3.12 mm.
  - Each is listed in the record with its distance and the M1/M2 items it keeps.
- **Stuck ICs:**
  - SOIC-14 cannot change face, because neither front face carries it. That covers U2219, U3203, U3404, U5112 and U5113
    on JL, and U4548, U4647, U6105, U7209 and U7409 on JR.
  - U3305, U8106 and U8203 (JL) and U7207 and U7307 (JR) find no clear front pose with their capacitors.
- **Re-site candidates:** for each stuck link, the link was shifted from -5 to +5 mm along its long axis, with the slot
  and the K end moved alike. No shift clears the front end of any of the 13 links. The record gives, for each link, the
  shift with the fewest front failures. Nothing is applied.

### Checks pass except the links and M1

- **Links:** 13 links keep body or tail-zone failures (JL 8, JR 5). There are 6 net-only failures against a limit of 7,
  and every loop is at least 2.0 mm.
- **M1 is below baseline:** JL goes from 208 to 191 and JR from 194 to 177.
  - Capacitors whose IC is stuck or moved alone find no room within 3.0 mm.
  - A shove try aimed at 3.0 mm runs first, but it finds no pose.
- **Checks that pass:**
  - K is byte-equal, and the lock is byte-equal.
  - There are 0 courtyard overlaps, by the box test and by DRC.
  - Footprint counts are unchanged.
  - Schematic parity and pad-net parity both show 0 differences.
  - M2 rises (JL 1 to 3, JR 4 to 5).
  - The ratsnest rises by 1.05 % on JL and 1.24 % on JR.
  - The pose check finds 0 mismatches.
  - Each board uses one pass.
- **Copper:** removed and counted. KiCad lists at most 199 items of one type.
  - JL: 204 tracks and 2 vias.
  - JR: 177 tracks and 1 via.

### Both runs are byte-identical, and the earlier runs still reproduce

- The two DS-270 runs match on 165 of 165 files.
- DS-269 matches on 73 of 73.
- Runs 2h, 2g and 2e match on 97 of 97, 97 of 97 and 90 of 90 files, with identical driver logs.
- K is still `c12c1616…`.

### DS-270 pipeline

- `run_all_270.sh` records the inputs, then runs `run_board_270.sh` for JL, JR and P side by side.
  - Each run works on its own copy: extract and flipped geometry (`extract_flipped.py`), `evict270.py run`, `apply270.py`
    with the face changes, DRC, `metrics270.py`, the link check, and `evict270.py resite-candidates`.
- It then runs `link_check_all.py` on K run 2h with all three candidates.

## DS-269 not accepted: JL and JR stop in the screen, and P clears every link failure but loses one M1 pair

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

### DS-269 pipeline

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
- The front-face height of the parts moved to the front face, against the panel. It is NOT ESTABLISHED.
- The independent review that DS-270 (3) calls for, covering JL, JR and P.
- Applying the re-site candidates. They are reported only.
