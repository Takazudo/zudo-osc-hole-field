# FH12 mounting pads to AGND (DS-304)

Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-fh12-mount-agnd-brief-20261201.md`, Revision 2
(DS-305, wt-a d6972149). Revision 1 raised one STOP on the refill check; DS-305 narrowed that term.

- Worktree: `/home/user/wt-b`, start commit `cbfe062a`.
- Every schematic and board here is an unvalidated draft. Nothing is adopted, limits are ASSUMED, and #318 stays HOLD.
- Records:
  - `stage0.json` (stage 0)
  - `stage1.json` (stage 1)
  - `result.json` (stage 2, every acceptance row)
  - `mount-agnd-boards.sha256` (the new copies, 584 entries)

## Refill check holds under Revision 2: all 39 tab shorts are pre-existing old-copper pairs, listed for rip-up

Revision 1 raised a STOP here. DS-305 closed it by narrowing the term.

**The Revision 2 term**, checked on the refilled scratch copies (`.circuit-cache/mntra-<id>/`):
- No shorting or clearance item between a mounting pad and a zone fill.
- No shorting or clearance item between a mounting pad and a part added since stage 3. On P those parts are J60102
  to J60602, SW201 and SW401.
- A short between a mounting pad and an old track or via is accepted only when two things hold:
  - the same item pair, by UUID, is in a refilled base report of either run;
  - the track or via is in the stage 3 copy (`.circuit-cache/fh12s3-<id>/`, by UUID).

**Result: all 39 shorts meet the term** (P 33, O1 1, O3 1, O5 4).

| Board | Shorting items (refilled base / refilled new) | Shorts naming a mounting pad, accepted |
| --- | --- | --- |
| P | 83 / 83 | 33 |
| O1 | 2 / 2 | 1 |
| O3 | 1 / 1 | 1 |
| O5 | 5 / 5 | 4 |

- No item fails the term, so there is no STOP.
- Each pair is listed against its board's rip-up in `result.json` under `refill.<board>.rip_up_list`. Each entry
  gives the mounting pad and the old copper with its UUID.
- The P list includes a +12V via and a −12V track.

## The tabs on P and the O boards are not grounded: they read connected only through void copper or old fill

**What the connectivity shows.** On P, O1, O3 and O5, the oracle shows the mounting pads joined to AGND only through
items that are not real ground connections:
- old tracks and vias. On P, 45 of them (37 segments, 8 vias) carry former mounting-pad net names, and KiCad loads them
  on AGND;
- the old stored fill.

**After rip-up they will show unconnected.** The unconnected rise of P +1 and O +0 does not mean the tabs are
grounded.

**Until each board's rip-up, no refill, DRC count or connectivity figure on these four boards is a statement about
the design.** Void copper under the tabs joins other nets to AGND (DS-305).

## Known limit: five older study wrappers name wt-a script folders

These older, non-variant wrappers name wt-a script folders, not caches. DS-305 lists them as a known limit; they are
not changed here and do not hold the merge.
- `scripts/stack/studies/mc04_s16_l0301_replan/checkpoints/c13/c13_wrapper.sh`
- `scripts/stack/studies/mc04_s16_l0301_replan/run-rev3/checkpoints/c13/c13_wrapper.sh`
- `scripts/stack/studies/mc04_s16b_l0301_continuation/checkpoints/k3/k3_wrapper.sh`
- `scripts/stack/studies/mc04_s16b_l0301_continuation/stopped-run-1/k3/k3_wrapper.sh`
- `scripts/stack/studies/mc04_s17_front_face_links/checkpoints/c3/c3_wrapper.sh`

## Stage 0 passed: the path fix reproduces the D stage 3 tree; 124 parts, 248 pads, 1.7241 mm to the nearest land

**Path fix.**
- `sub_toggle_variant/run_sub_s3.sh` now takes its sources by argument: `--rules-dir`, `--rules-list`,
  `--stage3-dir` and `--stage3-list`.
- The defaults are the durable `stage3-rules/` and `stage3/` copies, checked first against their hash lists (178 and
  175 entries).
- The re-run reproduced `stage3-tree.sha256` (5dcd8a1d…).
- No `.py` or `.sh` file in the six variant study directories names another worktree.
- The tracked `result-stage3.json` is kept. The re-run's copy differs only in capped DRC picks (`boards`,
  `L08_after_refill`), and all of its acceptance rows are true.

**Symbols and counts.**
- All four FH12 symbols carry MP1 and MP2 ("MOUNT", passive), so both tabs can take one net.
- Counts: K 62, P 42, JL 10, JR 7, O1/O3/O5 1 each, EL 0.
- All 248 pads are `unconnected-(…)` today.

**Geometry.**
- Every mounting pad is 1.7241 mm from its nearest contact land, in all four sizes.
- Rule 1 ("fh12 same-footprint lands", 0.20 mm, any two pads of one J7????? reference) covers that pair on all 7
  boards.

**ERC today.** 0 errors. No marker is on a mounting pin. O1, O3 and O5 each carry one AGND single-pin label warning.

## Stage 1 passed: 248 mounting pins on AGND, `none` byte-identical, verifier and ERC unchanged

**The switch.** `fh12_variant/variant.py --mount-net AGND|none`, also passed through `variant_joint.py`,
`variant_sub.py` and `run_sub.sh`. Default AGND.

**AGND run** (`.circuit-cache/mount-agnd/run`, prefix `subm-`):
- All 248 MP pins are on AGND, 0 elsewhere. No other pin differs from D stage 2.
- Verifier: PASS with 62 links, 124 FH12 parts, 26 pass-throughs and 6 joint sites. The 1,212 positions,
  `check2` and the retired list equal D stage 2.
- ERC: 0 errors on 8 boards and no new warning class. Removed warnings: the three "Label connected to only one pin:
  Global Label 'AGND'" on O1, O3 and O5.

**`none` run** (prefix `subn-`):
- All 194 tree files, `sub-master` and the run records are byte-identical to D stage 2.
- The netlists are identical once the date line and the tree prefix in the source path are left out.
- Two `result.json` keys differ, both named:
  - the master.net raw hash: a regen-all export; the hash with the date removed is equal;
  - `check1.field_picks`: added by DS-303 (2).

**`link_recheck/check.py`.** It reads the mounting net from the netlists. With the pins unconnected it reproduces
`link-check-stage3.json` (5ebaafc2…) and `mutations.json` (54086360…) byte for byte.

## Stage 2 rows all pass; the check exits 0

New copies: `.circuit-cache/mnta-<id>/`. Bases beside the AGND schematic: `.circuit-cache/mntb-<id>/`.

**Parity.**
- Intermediate (base board against the AGND schematic): K 124, P 84, JL 20, JR 14, O 2 each.
- Final: 0 on all 8 boards. EL is the cut EL board, only read, beside the AGND EL schematic.

**Boards.**
- Only the pad net lines of the mounting pads change: 124, 84, 20, 14, 2, 2 and 2 lines. The edit is to the text,
  and the oracle load shows no other pad net changed.
- 0 parts moved, 0 courtyard overlaps, 0 repeated UUIDs.
- On P, 45 old copper items (37 segments and 8 vias) still carry former mounting-pad net names in the file, and KiCad
  loads them on AGND. They are listed in the result.

**DRC.**
- No item puts a mounting pad against its own contact land.
- No type gains items. O1, O3 and O5 lose 2 clearance and 2 solder-mask items, and O1 and O5 lose 2 isolated-copper
  items.
- P's 69 new items are all in types at their cap; KiCad shows them in place of others.
- Capped types:
  - K, JL, JR: silk_over_copper, silk_overlap.
  - P: clearance (499), solder_mask_bridge, track_dangling (199).
  - The unconnected report is capped on K, JL and JR.

**Unconnected.** Exact ratsnest counts, which are not capped:

| Board | Rise | Pads already joined to AGND copper |
| --- | --- | --- |
| K | +124 | none |
| P | +1 | 83 of 84 |
| JL | +20 | none |
| JR | +14 | none |
| O1, O3, O5 | +0 each | all of them |

The total rise is 159, against a limit of 248.

**Refill check.** Holds under the Revision 2 term; see the first section.

**Link re-check.**
- 62 of 62 on the new copies, with every acceptance row true.
- The mounting row reads 248 on AGND.
- 10 of 10 mutations fail as required, including the mounting mutation (K J700102.MP1 set to +5V).

**Switch off.** `git diff cbfe062a -- boards schematic design symbols footprints` is empty.

**Reproducibility.** Two runs give equal tree hash lists. The only differing files are DRC reports, which the DS-287
comparison accepts. Fixed inputs and the earlier trees are unchanged. The lock is 297300b0…dbe8.

**Exit.** No STOP and no failed row, so `check_mount.py` exits 0.

## NOT RUN

- Copper to the mounting pads: each board's routing brief.
- Grounding the tabs for shielding or strain relief: a first-article item.
- The owner bundle tab net field: it stays UNASSIGNED until adoption.
- Zone refill in the stored boards, routing, and rip-up of void copper.
- Anything physical.
- Any refill, DRC count or connectivity figure on P, O1, O3 and O5 as a statement about the design. Void copper under
  the tabs joins other nets to AGND until each board's rip-up.

JR pilot note: against this task's JR netlist the pilot's parity reads 0, not 14. The pilot's own record stays as it is.

## How to reproduce

From the repository root, run these in order. KiCad goes through `scripts/kicad/run.sh`, serially.

1. `bash scripts/stack/studies/sub_toggle_variant/run_sub_s3.sh --stage3`
2. `python3 scripts/stack/studies/fh12_mount_agnd/stage0.py .circuit-cache/sub-toggle/s3 /mnt/project-files/osc-fh12-variant/stage3-rules/boards scripts/stack/studies/fh12_mount_agnd/stage0.json`
3. `bash scripts/stack/studies/sub_toggle_variant/run_sub.sh --variant .circuit-cache/mount-agnd/run subm- AGND`
4. `bash scripts/stack/studies/sub_toggle_variant/run_sub.sh --variant .circuit-cache/mount-agnd/none subn- none`
5. The `check.py` run on the DS-302 scratch tree (see `stage1.py`).
6. `python3 scripts/stack/studies/fh12_mount_agnd/stage1.py .circuit-cache/mount-agnd/run subm- .circuit-cache/mount-agnd/none subn- scripts/stack/studies/fh12_mount_agnd/stage1.json`
7. `bash scripts/stack/studies/fh12_mount_agnd/run_mount.sh --stage2`, which ends with `check_mount.py`.
