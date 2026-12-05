# JR block relief study (DS-327): scratch reliefs, not candidates

Unvalidated draft. Scratch placements only; nothing is adopted and #318 stays HOLD. Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-block-relief-study-brief-20261205.md` (Revision 1). Start commit dc054ef9. Base: `v8-osc-jack-right` (10239aee…) under `/mnt/project-files/osc-fh12-variant/eight-layer/boards/`.

DS-328: the base carries its -12V In4.Cu and +12V In5.Cu plane zones with generator names but not generator UUIDs (-12V bd74cd88 instead of 066cb0ce, +12V b7143357 instead of 6c9a7c09). The ruling keeps the study on 10239aee… unchanged, since a zone UUID alters no geometry. No script here selects a plane zone by UUID, and the trial preparation calls no plane step. Pilot 7 takes the re-identified board.

## Exit 0: no STOP

## Inputs equal to their pins, lock byte-equal, no change outside the folder

Seeded copies and tracked inputs checked before and after (`seed.py`); lock `297300b0…8dbe8`; `git status` outside the folder: 0 entries.

## Fixed parts untouched on every scratch board

apply_moves.py reloads each saved scratch board and compares footprints, pads, nets, rules, zones and rule areas with the base. The moved pads equal the host prediction to 0.0001 mm.

## No family is congruent: a family rule is not a part-by-part template (envelope, offset, mix4_vca not congruent; wavefolder, noise have one instance)

| Family | Instances matched against the first (parts matched / parts) | Verdict |
|---|---|---|
| envelope | E2 20/66, E3 13/45, E4 21/66, E5 17/66, E6 10/66 | not congruent |
| offset | A02 10/59, A03 9/59, A04 9/59, A05 15/59, A06 7/59 | not congruent |
| mix4_vca | M4B 16/106 | not congruent |
| wavefolder | - | one instance on JR: congruence cannot be tested; a family rule is its instance rule |
| noise | - | one instance on JR: congruence cannot be tested; a family rule is its instance rule |

ST-11: On JR all 987 family parts have an empty Role, Island and LogicalCellKey field; Block equals the sheet instance on 987 of them. On K Role is filled, but 26 of 549 role keys carry more than one Role value across their instances (DS-302: KiCad's field pick for multi-unit packages with mixed roles). The relief role key reads no netlist field (it comes from the instance sheets), so it is derivable on both boards without ST-11; a placer that keys on the netlist Role or Island (pcbgen/place.py role(), normalize_island()) needs ST-11 first.

## Demand: 259 unsited pins and 282 open edges, all assigned (3 pins outside the families)

| Family | Unsited pins (signal / rail / ground) | Open edges, no via site | Open edges, no channel |
|---|---|---|---|
| envelope | 80 (73 / 1 / 6) | 61 | 45 |
| offset | 104 (88 / 1 / 15) | 65 | 21 |
| mix4_vca | 56 (54 / 0 / 2) | 37 | 23 |
| wavefolder | 14 (12 / 0 / 2) | 10 | 6 |
| noise | 2 (2 / 0 / 0) | 1 | 0 |
| outside the families | 3 | 1 | 12 |

Top roles by open edges at their pins: offset OPA4196IDR@363.22,294.64+4u pad 5 (6 edges, 4 pins); offset TMUX7412FRRPR@172.72,104.14+4u pad 15 (6 edges, 4 pins); envelope TMUX7412FRRPR@1005.84,50.8+4u pad 15 (5 edges, 5 pins); offset TMUX7412FRRPR@553.72,66.04+4u pad 15 (5 edges, 4 pins); envelope TMUX7412FRRPR@447.04,82.55+4u pad 15 (5 edges, 3 pins); envelope TMUX7412FRRPR@1005.84,50.8+4u pad 1 (4 edges, 5 pins).

Main causes of the unsited pins: own part 145, earlier copper 74, another part's pad (opposite face) 20, keep-out 15, node copper 5.

## Level 1 moves 3 parts: only 3 of 15 generalised shifts are legal in every instance

Shifts read: 15 usable rows; skipped moved part in another instance or family 3, pin role not unsited after pilot 6 class 6 33, no shift found 96.

| Level | Family | Parts moved | Largest move mm | Face changes | Parts without seat | Level 3 mm² | Verdict |
|---|---|---|---|---|---|---|---|
| 1 | envelope | 1 | 0.25 | 0 | - | - | accepted |
| 1 | offset | 0 | 0.0 | 0 | - | - | no relief: no shift is legal in every instance where its pin role is unsited |
| 1 | mix4_vca | 2 | 1.0 | 0 | - | - | accepted |
| 1 | wavefolder | 0 | 0.0 | 0 | - | - | no relief: no shift is legal in every instance where its pin role is unsited |
| 1 | noise | 0 | 0.0 | 0 | - | - | no relief: no shift is legal in every instance where its pin role is unsited |
| 2 | envelope | 55 | 21.8893 | 0 | 66 | 695.1159 | accepted as partial: 66 parts found no seat; level 3 area measured |
| 2 | offset | 42 | 32.7025 | 4 | 70 | 579.6339 | accepted as partial: 70 parts found no seat; level 3 area measured |
| 2 | mix4_vca | 15 | 16.375 | 0 | 57 | 322.489 | accepted as partial: 57 parts found no seat; level 3 area measured |
| 2 | wavefolder | 2 | 2.136 | 0 | 11 | 102.3203 | accepted as partial: 11 parts found no seat; level 3 area measured |
| 2 | noise | 0 | 0.0 | 0 | 0 | 0 | no fine-pitch part in the family: level 2 does not apply |

## Level 2 leaves 204 parts without a seat: no family's reserve fits inside its regions (noise has no fine-pitch part)

Rings per fine-pitch part: 1.0 mm 42, 1.25 mm 1, 1.75 mm 1, 2.0 mm 4, 2.25 mm 1, 2.5 mm 1, 2.75 mm 2. Parts without a seat by reason: seat-searched with no legal seat 135 (all have M1, M2 or M3 guard partners; per the records, 12 failed on the guard alone and 123 also had seats fail on courtyard, region or reserve); pad in the reserve but the part belongs to another instance 69 (never seat-searched). Level 3 board sum 1699.5591 mm² is the courtyard area of the 135 searched parts only; the 69 unsearched parts are excluded.

## Geometry and guards pass on both JR scratch boards

| Level | Geometry | Guards | New DRC errors | Parity | Courtyard overlaps |
|---|---|---|---|---|---|
| 1 | pass | pass | 0 | 0 | 0 |
| 2 | pass | pass | 0 | 0 | 0 |

T1 to T3: the FH12 footprints are identical to the base, and T1 to T3 read nothing else, so they are as on the base. `scripts/stack/geometry/check.py` reads only tracked design sources; it was run, and its tracked report is unchanged.

## Via sites: the trial leaves 229 unsited signal pins on the base, 222 on level 2

The two figures are not on the same connection set: class 6 works on 2163 connections on level 2 against 2128 on the base, because moved parts change which pins sit at open-edge ends.

| Board | Census free 1/2/3 mm | Greedy 1/2/3 mm | No site alone 1/2/3 mm | Stacked different-net pairs | Trial escapes | Trial M1 | Trial M2 nodes | Class 6 completed | Trial unsited (signal) | Unsited by class |
|---|---|---|---|---|---|---|---|---|---|---|
| base | 1983/2081/2122 | 1862/1940/1972 | 297/199/158 | 549 | 280 of 280 | 194 of 194 | 53 of 56 | 1869 of 2128 | 259 (229) | {'Default': 229, 'Ground': 28, 'Rails': 2} |
| level 1 | 1985/2082/2122 | 1862/1941/1974 | 295/198/158 | 550 | 280 of 280 | 194 of 194 | 53 of 56 | 1872 of 2128 | 256 (226) | {'Default': 226, 'Ground': 28, 'Rails': 2} |
| level 2 | 2003/2105/2141 | 1880/1963/1993 | 277/175/139 | 535 | 280 of 280 | 194 of 194 | 53 of 56 | 1916 of 2163 | 247 (222) | {'Default': 222, 'Ground': 23, 'Rails': 2} |

## The base trial reproduces pilot 6's class 1 to 6 figures and records

Pilot 6: {"escapes": "280 of 280", "m1": "194 of 194", "class6_connections": 2128, "class6_completed": 1869, "unsited_by_class": {"Default": 229, "Ground": 28, "Rails": 2}, "unsited_pins": 259}. Base trial: {"escapes": "280 of 280", "escape_signal_vias": 118, "m1": "194 of 194", "m1_via_failed": 0, "m2_nodes": 56, "m2_nodes_complete": 53, "class6_connections": 2128, "class6_completed": 1869, "unsited_pins": 259, "unsited_signal_pins": 229, "unsited_by_class": {"Default": 229, "Ground": 28, "Rails": 2}, "unsited_by_cause": {"earlier copper": 74, "inverting-node copper": 5, "keep-out": 15, "opposite-face pad": 20, "same-face pad (own part)": 145}}. the brief's baseline of 234 unsited signal pins is pilot 5's figure; pilot 6's class 6 record gives 229 unsited Default (signal) pins.

## K carry-over: level 2 fits no family on K either (125 parts without a seat); level 1 is not carried

Level 1: level 1's rules are keyed by JR roles (relief analysis shifts of JR pins); stage 0 item 3 shows JR and K hold different parts of the shared instances, so no JR role exists on K.

| Family | Level 2 on K | Parts moved | Face changes | Parts without seat | Level 3 mm² |
|---|---|---|---|---|---|
| envelope | accepted as partial: 109 parts found no seat; level 3 area measured | 62 | 1 | 109 | 951.2802 |
| offset | accepted as partial: 12 parts found no seat; level 3 area measured | 4 | 0 | 12 | 49.3116 |
| mix4_vca | no fine-pitch part in the family: level 2 does not apply | 0 | 0 | 0 | 0 |
| wavefolder | accepted as partial: 4 parts found no seat; level 3 area measured | 3 | 0 | 4 | 18.4101 |
| noise | no fine-pitch part in the family: level 2 does not apply | 0 | 0 | 0 | 0 |

A family rule cannot be a part-by-part template: no family is congruent on JR (stage 0 item 2) and JR and K hold different parts of the same instances. What carries is the level 2 rule itself: a reserve ring around each fine-pitch part (smallest ring that gives every pin a site), entered in the front-board placer (front_replace place_277 seating and rounds) as a keep-out for other parts' pads before free parts are placed, with the guard filter (M1, M2, M3 not worse) as a seat condition. It keys on the fine-pitch part itself (pad pitch) and on the instance named in the sheet file, so it needs neither the relief role key nor ST-11; a role-keyed level 1 rule would need a role key read from the sheets (stable on both boards) or ST-11 fixed first if it is read from the netlist Role field. No source is edited (NOT RUN).

## Reproducibility holds: run 2 of stages 2 and 3 (560 files, 449 byte-identical, 111 equal after the named terms)

Terms (DS-287): boards, records and pictures byte-identical. The only normalisation is the run folder name inside recorded paths. Timing fields are removed (including the trial wall time), and a trial hash list may differ only in rows of records that are equal after that. DRC is compared by parity, courtyard, per-type and unconnected counts and error items (`repro.json`). Every board and move list is byte-identical. Run 2 ran every step from the seeded copies, including the base proof reads and the base trial that run 1 kept from its second launch.

Pictures: the 12 pictures were rebuilt from the run 2 proof reads, levels and trials and compared with the tracked ones (built from run 1): 12 byte-identical, 0 differ.

## Attempts and interruptions are recorded in attempts.json

- 1: regen-all at the start: the first call ran past the Bash timeout into the background and a second copy was started while it still ran; the second was stopped; the first ended rc 0 with circuit:check PASS; regen-all was then rerun alone for a clean log (rc 0, no tracked change)
- 2: seed.py inputs-before check: board definitions were first pinned at d23e1bc1; a later verify found them changed since (a835f16f, the eight-layer definitions, DS-319 stage 2) and the pin was moved to the start commit dc054ef9, which matches the v8 base; the before-record of that first check is kept as it was
- 3: first level script runs (development): two runs stopped by hand because the seat search was too slow (about 15 CPU minutes without finishing); a courtyard prefilter and a pad-centre guard prefilter were added (necessary conditions only, same results)
- 4: queued base proof read (heavy-guard): stopped while still queued behind another worktree's heavy run, before it started; its work was folded into run 1
- 5: run 1 of stages 2 and 3, first launch: STOPPED by the executor: the level 1 scratch board's native DRC showed a new error-severity item, shorting_items between U5203 pad 5 (AGND, moved 2.0 mm by a level 1 shift) and the TN through-hole pad of J1208. The legality test checked courtyards, regions, pad keep-outs and reserves, but not pad-to-pad, pad-to-hole or pad-to-edge clearance. Fix: rb_lib.State.legal now keeps the class clearance between pads sharing a copper layer, the hole clearance to every drill, hole to hole, and the copper-to-edge clearance, each with the census margin of 0.01 mm, unless the base pair was already closer. The stopped run's outputs (levels, moves, scratch boards, the base and L1 proof reads) were deleted and are not reused
- 6: run 1, second launch (after the clearance fix): the base proof reads and the base trial completed (the base trial equals pilot 6: records of classes 1 to 6 equal apart from process time, board after class 6 and class 6 proposal byte-identical); the level 1 trial completed; the level 2 scratch board showed six new DRC error-severity items (two courtyards_overlap where a moved courtyard touched a jack courtyard edge, three pth_inside_courtyard where a moved courtyard held a jack's plated hole, one items_not_allowed where a moved courtyard entered a POWER keep-out), so the trial gate gave it no trial, and proof.py then failed on a path. Fix: legality now treats a touching courtyard as an overlap (KiCad's test), refuses a courtyard holding another part's hole and a hole inside another courtyard, and refuses a courtyard entering a keep-out that forbids pads (all generator keep-outs forbid pads, tracks and vias together), each unless the base already had it. The levels, moves, scratch boards and level proof reads and the level 1 trial of this launch are deleted and not reused; the base proof reads and the base trial are kept (their inputs and scripts do not depend on the levels) and the run is completed with KEEP_BASE=1
- 7: run 2, first launch (started early to overlap): stopped by the executor after the run 1 level 2 finding, during its proof reads; all its output is deleted and not reused
- 8: run 1 step 5 (proof.py) in the chained launch: proof.py failed (rc 1) on the class 2 record: it subtracted the M1 pair and failure lists instead of their lengths; the figure was fixed to use list lengths and step 5 alone was rerun on the unchanged run 1 trees (rc 0, log run1-step5-rerun.log); run 2, started by the same chain before the fix, reaches step 5 with the fixed script
- 9: first Reproducibility compare (repro.py): 4 of 560 files differed: proof-jr.json in the trial wall time string only, and the three trial hash lists (files.sha256) in the rows of the class 2 to 6 records, which differ only in process_sec; repro.py's timing terms were widened to the 'wall' field and to hash-list rows of records that are themselves equal after the timing fields, and the compare was rerun (0 differ); every board, move list and picture is byte-identical in both compares

## Which scratch board pilot 7 should route

Superseded by DS-331: level 2 is not adopted and is not replayed; pilot 7 starts from pilot 6b's final board. The executor's recommendation below is kept as written.

The level 2 scratch board (`.circuit-cache/jr-relief2-scratch/run1/jr-L2/`, durable copy under `jr-block-relief/`, scratch, not a candidate). It leaves 222 unsited signal pins after class 6, against 229 on the base, with escapes 280 of 280, M1 194 of 194 and M2 nodes 53 of 56. Pilot 7 takes the DS-328 re-identified board, so the moves of this level must first be replayed on it (`.circuit-cache/jr-relief2-run/run1/moves-jr/moves-L2.json`, in the durable copy under `records/`). Class 6 completes 1916 of 2163 connections on it, against 1869 of 2128 on the base (moved parts change which pins sit at open-edge ends).

## What does not fit inside the regions

Level 2's reserves need 1699.5591 mm² of courtyard area on JR that no legal seat inside the regions takes. Per family: envelope 695.1159 mm²; offset 579.6339 mm²; mix4_vca 322.489 mm²; wavefolder 102.3203 mm². On K: envelope 951.2802 mm²; offset 49.3116 mm²; wavefolder 18.4101 mm². This is the courtyard area of the 135 seat-searched parts only; the 69 parts held by another instance's reserve are excluded. The main cause is the "not farther than base" M1/M2 distance guard, which rejects most candidate seats (for example 289,126 of 289,651 for C4117), not area alone, so the figure is not a board-area requirement. No statement on board area beyond it.

## Pictures are in pictures/

`family-jr-*.svgz` and `family-k-*.svgz`: per family, the instance with the most level 2 moves, base left and level 2 right (moved parts orange, fine-pitch owners blue). `board-jr-L2.svgz`: JR base trial against the level 2 trial, pins with no via site after class 6 (red before, blue after). `board-k-L2.svgz`: K base against K level 2, census pins with no free site at 2.0 mm.

## NOT RUN

- classes 7 to 9 and any estimate of channels gained (pilot 7 measures them)
- changing the placement source, rerunning the variant chain, the link re-check on a new placement
- any electrical check beyond the M1, M2 and M3 distance guards: loop areas, stability, crosstalk
- a smaller signal via, via in the pad for signal pins, hand finishing
- board outline or region changes (level 3 is a measurement only)
- assembly effects of a face change, the fabricator's review, physical fit and any first article
- JL, P and EL
- the fan-out trial on K (brief: no trial on K)
- FH12 terms T1 to T3 recomputed on the scratch boards: shown as on the base by identical FH12 footprints (the only inputs of T1 to T3)

## Files

`stage0.json`, `demand.json`, `levels.json`, `proof.json`, `k-carry.json`, `result.json`, `attempts.json`, `repro.json`, `pictures/` (one per family, one per board), and the scripts. Large records, the scratch boards and the logs are in `/mnt/project-files/osc-fh12-variant/jr-block-relief/` with `SHA256SUMS`, listed in `durable-files.sha256`.
