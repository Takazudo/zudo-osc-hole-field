# K capacity census for S3

This is an unvalidated, bounded scratch study, run on a manager request after DS-343 while the owner's choice of a way out is pending. K's tracked board, every generator, the partition input and the definitions are unchanged. Nothing is adopted, and #318 stays HOLD.

- **K board:** the run 2h K candidate `k-candidate.kicad_pcb`, sha `c12c1616…`. The K link slot preparation used the same board. The copy came from the read-only sibling worktree `wt-b`.
- **K keep-outs:** the footprint keep-outs of the tracked `boards/osc-core/osc-core.kicad_pcb`, read only. The candidate carries no rule areas.
- **Slots:**
  - as now: `scripts/stack/studies/k_link_slots/b0-slots.json`;
  - lengthened: `/mnt/project-files/osc-fh12-variant/k-link-slots-prep/records/b3-slots.json`.
- **S3 parts:** the 357 parts of `.circuit-cache/jr-ways-out/s3m/plan.json`, at their JR base seats.
- **Scratch:** `.circuit-cache/k-capacity/`. Records are in `records/`.
- **Oracle:** KiCad 10.0.6 through `scripts/kicad/run.sh`. DRC ran through heavy-guard.

## K's free area is about 28 times what S3's front courtyards need, and about 14 times the rear

The free area is K's outline less courtyards, through-hole pads, footprint keep-outs, link slots and, on B.Cu, the 62 K-side link connector boxes. Each face's free area is one connected piece. The K outline is 75,077.0 mm².

| Face | Slots | Free mm² | Courtyards | Keep-outs | Slots | K link connectors | Of which locked hardware courtyards |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F.Cu | as now | 42,834.9 | 31,105.4 | 71.7 | 1,048.5 | — | 441.7 |
| F.Cu | lengthened | 42,728.1 | 31,105.4 | 71.7 | 1,166.1 | — | 441.7 |
| B.Cu | as now | 42,091.3 | 21,484.9 | 5,432.3 | 1,048.5 | 5,814.5 | 255.0 |
| B.Cu | lengthened | 41,989.6 | 21,484.9 | 5,432.3 | 1,166.1 | 5,814.5 | 255.0 |

- **Need against free:** F.Cu 0.035, B.Cu 0.072, with either slot form.
- **Gross figure:** the free area does not account for packing, routing channels or via room; item 3 tests packing.
- **K link connectors:** the candidate does not carry its 62 K-side FH12 connectors, so their B.Cu boxes from `b0-slots.json` are subtracted here.

## S3 needs 4,520 mm² of courtyard and about 1,070 via sites

| Block | Parts | F.Cu mm² | B.Cu mm² | Fan-out pins on C4 (signal sited / not; rail or ground sited / not) | M1 plane vias |
| --- | --- | --- | --- | --- | --- |
| M4B | 93 | 403.5 | 765.1 | 104 / 23; 107 / 15 | 22 |
| M4A | 70 | 341.4 | 522.7 | 73 / 17; 96 / 21 | 20 |
| E5 | 56 | 185.9 | 568.1 | 63 / 12; 59 / 7 | 12 |
| E6 | 56 | 211.0 | 542.9 | 63 / 11; 62 / 5 | 12 |
| W1 | 47 | 200.0 | 383.7 | 59 / 7; 58 / 8 | 10 |
| E3 | 35 | 162.8 | 233.2 | 44 / 8; 53 / 7 | 8 |
| Total | 357 | 1,504.6 | 3,015.7 | 406 / 78; 435 / 63 | 84 |

- **Via sites:** these are the C4 trial's class 6 fan-out pins of these parts, 982 in all, of which 141 had no site on JR. The M1 plane vias add one per bypass pair: 84 pairs.
- **Area method:** courtyard areas here are the union per part. Stage 1a's 1,558 / 3,109 mm² used a different sum, so the figures differ by a few percent.

## The rough fit seats all 357 parts on K with 0 DRC errors, but 117 parts land more than 10 mm from their seed

| Item | Result |
| --- | --- |
| Seated | 357 of 357; 0 face changes |
| Displacement from seed | median 6.4 mm, maximum 41.4 mm; 117 over 10 mm, 16 over 25 mm |
| Scratch board check (`kc_place.py`) | PASS: every K footprint keeps its pose and pad nets; only the 357 parts were added; 243 nets were created by name |
| Native DRC, scratch board | 0 errors (candidate: 0); warnings unchanged |
| Courtyard check, seated parts | 0 overlaps on their face; 0 outside the outline |
| Schematic parity | NOT RUN: the scratch K folder holds no schematic |

The scratch board is `.circuit-cache/k-capacity/kfit/osc-core.kicad_pcb`, sha `c3587e02…`.

| Block | Seed (KiCad frame) | Links | Median mm | Max mm | Over 10 mm | Over 25 mm |
| --- | --- | --- | --- | --- | --- | --- |
| M4B | 361.5, 166.2 | L03, L04, L05, L07 | 4.2 | 23.2 | 12 | 0 |
| M4A | 336.9, 119.0 | L01, L02, L03, L04 | 4.0 | 19.6 | 13 | 0 |
| E5 | 352.5, 171.5 | L05, L06, L07, L08 | 7.7 | 36.1 | 20 | 1 |
| E6 | 340.8, 140.8 | L05, L06, L08 | 10.5 | 39.5 | 28 | 4 |
| W1 | 310.6, 165.4 | L04, L06, L07 | 7.4 | 41.4 | 18 | 4 |
| E3 | 328.1, 186.6 | L05, L06 | 15.2 | 38.1 | 26 | 7 |

### The fit test is a courtyard-area fit, not level 2 itself

- **Why not level 2 itself:** `levels.py` and `rb_lib` need the parts' region instances on the board definition. K has none for these blocks, and the candidate does not carry the parts.
- **What `kc_fit.py` keeps from level 2:** the 0.125 mm grid, the nearest-seat order (displacement, then dy, then dx), no window, and the other face when the own face has no seat.
- **What it drops:** level 2's guards (M1, M2 and M3 distances), fan-out reserves and pad-level legality. It seats each part's courtyard bounding box on free raster cells, grown by one cell. Pads are checked by the DRC afterwards.
- **Seeds:**
  - Each block keeps its JR layout and faces (ASSUMED).
  - It is centred on the mean K connector centre of the links that carry its ties.
  - Blocks are placed largest first, from the seed outward.
- **What the spread means:** the large displacements show the blocks do not stay compact near their links. Bypass and node distances would break level 2's guards. That is NOT RUN here.

## No clear L08 slot site exists for J702001 as placed: the best straight site meets L01's slot and K connector

J702001 has the same orientation as J701301, so its cable leaves towards −x at y 87.25 (KiCad frame). The slot sits d mm short of the connector, and the K connector 9.45 mm beyond the slot, as on all seven links. The scan ran d from 9.75 to 45 mm in 0.25 mm steps. The lengthened slot (straight part 21.5 mm, r 0.75 mm) was checked against a 2.0 mm web (ASSUMED as in B3) and 0.2 mm to pads.

| Candidate | Slot centre | K connector box | Conflicts |
| --- | --- | --- | --- |
| Fewest conflicts, d 27.5 | 380.5, 87.25 | 368.0, 74.45 to 374.1, 100.05 | 2: web 0.4 mm to L01's slot; box overlaps L01's K connector |
| Fewest clear of other links, d 43.0 | 365.0, 87.25 | 352.5, 74.45 to 358.6, 100.05 | 18: B courtyards C4137, U4121, U4129 under the box; the slot meets RV4302, R4338, R4383, U4340 and their pads |
| d 9.75 (the shortest on the seven links) | 398.25, 87.25 | — | 32: K parts numbered 83xx and 43xx (courtyards and pads) |

- **Why:** J702001 sits beside J701301 on JR, so a straight cable lands in L01's corridor on K.
- **What would clear it:** a clean site needs J702001 moved on JR to a free y band, or the K parts at d 43 re-seated. Both are NOT RUN.
- **In the fit test:** the d 43 candidate was used as an obstacle.

## NOT RUN

| Item | Reason |
| --- | --- |
| Level 2 guards, fan-out reserves and via sites on K for the seated parts | the fit test is courtyard-only (see above) |
| Routing on K, K's routing load, K's -12V/+12V plane impact | not in this request |
| Re-siting J702001 on JR or re-seating K parts for L08 | not in this request; the conflicts are listed |
| Schematic parity on the scratch K board | no schematic beside it |
| Slots and keep-outs drawn on the scratch K board | the fit treats them as obstacles; the DRC board carries neither |
| Edits to K's tracked board, generators, definitions or partition input | excluded by the request |
| Signal, crosstalk, noise and cable effects of the ties | NOT RUN by design (Addendum 1) |
| Any quote, order or fabricator contact | never |

## Files

- `kc_extract.py`: oracle extract.
- `kc_census.py`: items 1, 2 and 4.
- `kc_fit.py`: item 3 seats.
- `kc_place.py`: oracle; writes the scratch board.
- `records/`: `census.json`, `seats.json`, `place.json`, `drc-summary.json`, `seat-check.json`.
