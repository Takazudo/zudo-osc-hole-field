# FH12 mounting pads to AGND (DS-304)

Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-fh12-mount-agnd-brief-20261201.md`, Revision 1.

- Worktree: `/home/user/wt-b`, start commit `cbfe062a`.
- Every schematic and board here is an unvalidated draft. Nothing is adopted, limits are ASSUMED, and #318 stays HOLD.
- Records:
  - `stage0.json` (stage 0)
  - `stage1.json` (stage 1)
  - `result.json` (stage 2, every acceptance row)
  - `mount-agnd-boards.sha256` (the new copies, 584 entries)

## STOP: shorts on the refilled P and O copies name a mounting pad

The STOP was raised. The shorts are on the refilled scratch copies (`.circuit-cache/mntra-<id>/`).

**What the shorts are.** In every case the other item is an old track or via. These are void copper from earlier
routing, overlapping a tab land.

**Per board, refilled base against refilled new:**

| Board | Shorting items (base / new) | Naming a mounting pad |
| --- | --- | --- |
| P | 83 / 83 | 33 |
| O1 | 2 / 2 | 1 |
| O3 | 1 / 1 | 1 |
| O5 | 5 / 5 | 4 |

The P overlaps include a +12V via and a −12V track.

**What the shorts are not.**
- Every pair is in the refilled base report as well. KiCad reports only a few items per short, and the extra P items
  it reports here are other pairs of the same unchanged copper.
- None is against a zone fill.
- No clearance item puts a mounting pad against a zone.

**Why it still matters.** With the tabs on AGND, this old copper would join signal and rail nets to AGND. Rip-up of
void copper is outside this brief (NOT RUN).

**Effect on the result.**
- The Refill check row fails its literal term ("no shorting_items").
- `check_mount.py` exits 1.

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

## Stage 2 rows pass except Refill check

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

**Refill check.** Failed; see the STOP above.

**Link re-check.**
- 62 of 62 on the new copies, with every acceptance row true.
- The mounting row reads 248 on AGND.
- 10 of 10 mutations fail as required, including the mounting mutation (K J700102.MP1 set to +5V).

**Switch off.** `git diff cbfe062a -- boards schematic design symbols footprints` is empty.

**Reproducibility.** Two runs give equal tree hash lists. The only differing files are DRC reports, which the DS-287
comparison accepts. Fixed inputs and the earlier trees are unchanged. The lock is 297300b0…dbe8.

**Exit.** `check_mount.py` exits 1 because of the Refill check failure and the STOP.

## NOT RUN

- Copper to the mounting pads: each board's routing brief.
- Grounding the tabs for shielding or strain relief: a first-article item.
- The owner bundle tab net field: it stays UNASSIGNED until adoption.
- Zone refill in the stored boards, routing, and rip-up of void copper.
- Anything physical.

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
