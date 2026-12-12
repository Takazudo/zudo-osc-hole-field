# Focused result check: FH12 mounting pads to AGND, 2026-12-01

Subject: wt-b `cbfe062a..fb3bd7c0` (9288a56f, 9e6c2b50, 566b1fef, fb3bd7c0), brief Revision 2, DS-304 and DS-305.
Every item below I re-derived with my own scripts. The only files I wrote are in the session scratchpad, in a shared
clone there, and in `wt-a/.circuit-cache/review-cd/`. `find -newer` shows no file written in wt-b. Every board here is an
unvalidated draft. Nothing is adopted, and #318 stays HOLD.

## Verdict: all six items pass and the path fix reproduces; no BLOCKING finding

## Item 1 passes: the `none` tree is byte-identical to the tree before the task

- **The tree.** `mount-agnd/none/tree.sha256` equals `sub-toggle/run/tree.sha256` line for line (194 entries) once the
  `subn-` and `subv-` prefixes are dropped.
  - The pre-task tree still verifies against its own list, with 0 mismatches.
  - `diff -r` finds 0 differing files between each `subn-<id>` and `subv-<id>`.
- **The netlists and run records.** I compared both netlists and the run records with the date and source lines removed.
  `link-gate-variant.json`, `board-net-tokens.json`, `variant-partition.json`, `floorplan-overlay.json` and the SUB
  allocation are equal.
- **The AGND netlists** against the `none` netlists: no pin differs except the MP pins, on any of the 8 boards.

## Item 2 passes: 248 pins and 248 pads on AGND, parity 0 on all 8 boards

My own count, by board:

| | K | P | JL | JR | O1 | O3 | O5 | EL | Total |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| MP pins on AGND in the netlists | 124 | 84 | 20 | 14 | 2 | 2 | 2 | 0 | 248 |
| MP pads on AGND in the `mnta` boards | 124 | 84 | 20 | 14 | 2 | 2 | 2 | — | 248 |

No MP pin or pad is on another net.

I ran native DRC myself (KiCad 10.0.6, `run.sh`, serially, `--schematic-parity`) on copies of the seven `mnta` boards and
the `mntp` EL board:

- schematic parity 0 and courtyard overlaps 0 on all 8;
- P has 464 unconnected items, against 463 at D stage 3 (+1, as recorded);
- the unconnected report stops at its 499 cap on K, JL and JR.

## Item 3 passes: each board differs from its base only in mounting-pad nets

- **Bases.** `mntb-<id>` is byte-equal to its base: `subs3-<id>` for K and P, the durable `fh12s3r-<id>` for the others.
- **Text diff.** The only changed lines are `(net …)` lines: 124, 84, 20, 14, 2, 2 and 2.
- **Parsed boards.** Every pad that changed is an MP pad of a J7nnnnn part, going from `unconnected-(…)` to AGND. No other
  pad net changed, and every item outside the footprints is identical.
- **Hash list.** `mount-agnd-boards.sha256` (584 entries) verifies against the cache, and the tracked copy is equal to it.

## Item 4 passes: link re-check 62/62, and the mounting mutation fails

I extracted the seven new boards myself through the oracle. Every extract is byte-equal to the executor's. I then ran
`recheck_mount.py` at fb3bd7c0 in a scratch tree; the EL extract is the executor's stage 3 one.

- Both outputs are byte-equal to the executor's: `link-check.json` `c0470959…` and `link-mutations.json` `1d69d1d5…`.
- Every acceptance row is true, including `mounting_pads_on_the_netlist_net`, and there is no STOP.
- The mounting row reads 248 on AGND: K 124, P 84, JL 20, JR 14, O 2 each.
- 10 of 10 mutations fail. The mounting mutation (K J700102.MP1 set to +5V) turns the mounting row false.

## Item 5 passes: no tracked script reads a worktree cache by absolute path

`git grep` at fb3bd7c0 over the `.py` and `.sh` files finds no absolute path into a `.circuit-cache`. The only
`/home/user/wt-a` paths are the five known `mc04_s16`, `mc04_s16b` and `mc04_s17` wrappers. They name wt-a script
folders and the guard script, not caches. This is the DS-305 known limit.

`run_sub_s3.sh` and `run_mount.sh` take their sources from `/mnt/project-files/osc-fh12-variant/` and check them against
the hash lists. On my check the counts are 178/178, 175/175 and the D stage 3 tree with 0 mismatches. They read the
DS-269 record from its durable copy.

## Item 6 passes: the oracle load shows every mounting pad on AGND and no item off the netlist

I wrote my own pcbnew script. On each of the 7 boards it found:

- every MP pad on AGND;
- 0 pads, tracks, vias or non-rule-area zones on a net absent from that board's netlist.

There are 600 netlist nets on P and 12 on each O board.

One thing the load hides on P: 45 old items (37 segments, 8 vias) still carry `unconnected-(J7…-MOUNT-PadMPn)` names in
the file. The oracle loads all 45 on AGND; I confirmed this by UUID. See note N1.

## Refill spot check: all 39 tab shorts are pairs already in the refilled base reports

I checked every listed short, not a sample: P 33, O1 1, O3 1 and O5 4. For each, the UUID pair of the `shorting_items`
entry in the refilled new report also appears in a refilled base report (`drc-refill-<key>-base.json`, either run).
Examples:

- J704801.MP1 against a +12V via, `d5bb75ec…`;
- J702001.MP1 against an old track, `dfd0e65c…`;
- J702201.MP2 against a track `6722da6a…` and a via `00d402f5…`.

No item names a zone. The other refilled items naming a mounting pad are all `clearance` items against old tracks or vias,
each also in the base report: P 15, O1 2, O3 1. The clearance totals are unchanged (P 70/70, O1 3/3, O3 2/2).

## Path fix reproduces the D stage 3 tree from the durable copies: 209/209

I ran the board-producing steps of `run_sub_s3.sh` at fb3bd7c0 in a shared clone, with its default durable sources:

- place, plan, re-net and refill;
- then DRC on the two base copies, which writes their `.kicad_prl`.

The inputs were copies of `subv-*`, `eljs4-osc-control`, `sub-toggle/run` and `sub-master`. The resulting
`subs3-*`, `subs3base-*` and `subs3refill-*` tree equals `stage3-tree.sha256`, 209 of 209. The switch-off diff
`cbfe062a..fb3bd7c0 -- boards schematic design symbols footprints` is empty.

## Notes

- **N1. Stale names in the P file text.** The 45 old P items still name the former mounting nets. Only the oracle
  re-resolves them to AGND; a text-level reader sees 45 items on nets absent from the netlist. This is void copper, already
  listed for P's rip-up (DS-305), and does not change item 6.
- **N2. Item 1 compares against the stored tree.** It uses the pre-task tree still held in the cache, verified against its
  own hash list, not a fresh rebuild at cbfe062a.
- **N3. The path-fix reproduction was trimmed.** It ran once and left out the new-board DRC, the link re-check and
  `check_sub_s3.py`. The executor's full two-run record covers those.

## NOT RUN

| Check | Reason |
| --- | --- |
| Full `run_sub_s3.sh` and `run_mount.sh`, two runs each | They write into wt-b's cache; the trimmed path-fix run and my own DRC and oracle loads stand in |
| A fresh `variant.py --mount-net none` rebuild from cbfe062a | Needs the whole variant input cache in a clone; item 1 rests on the stored pre-task tree |
| ERC on the 8 boards, `pnpm circuit:check`, `regen-all.sh` | Not re-run; the review stays read-only |
| Unfilled DRC on the new boards, item by item (the term on a mounting pad against its own contact land) | Covered only through the refilled reports and the 1.7241 mm geometry in the record |
| Copper to the tabs, routing, rip-up, refill in the stored boards; grounding the tabs for shielding or strain; anything physical | Outside this check (brief NOT RUN list) |
