# FH12 mounting pads to AGND in the variant source (DS-290, DS-296, DS-303), Revision 2

Status: Revision 2 (DS-305). Bounded task, no separate brief review; a focused result check follows. Limits ASSUMED.
Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Principle

Each FH12 has two metal mounting tabs, pads `MP1` and `MP2`: 124 connectors, 248 pads. Today every pad is on its
own `unconnected-(…)` net. The owner bundle lists the tabs as metal fittings with no net assigned and forbids
nothing. In the variant they take AGND, in the source, on all seven boards that carry an FH12. This is a net
assignment only. No part moves and no copper is drawn.

## Scope

- Runs in the second worktree on top of cbfe062a. It does not touch the first worktree, its cache or the JR pilot.
- Edits: `scripts/stack/studies/fh12_variant/variant.py` and its overlay, the study scripts that place or check
  FH12 parts, and a new study directory `scripts/stack/studies/fh12_mount_agnd/`.
- The assignment is a parameter of the variant: mounting net `AGND` by default, `none` to rebuild the earlier tree.
- Nothing under `design/`, `boards/`, `schematic/`, `symbols/` or `footprints/` changes. With the switch off,
  every tracked output is byte-identical.
- The owner bundle is not edited. Its net field for the tabs stays UNASSIGNED until adoption.

## Start

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed first; the start commit is recorded
  after that. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- `git add` by path only.
- No script reads another worktree's cache by path. Source boards and rule files come by argument, default to the
  durable store under `/mnt/project-files/osc-fh12-variant/`, and are checked against their hash lists.

## Stage 0, one fix and an inventory

1. **Path fix.** `scripts/stack/studies/sub_toggle_variant/run_sub_s3.sh` takes the K source board and the rule
   files by argument, defaulting to the durable `stage3/` and `stage3-rules/` copies, checked against
   `boards.sha256` (175) and `fh12s3r-boards.sha256` (178). Re-run it: the D stage 3 tree must equal
   `stage3-tree.sha256`. Search every study script of the variant for another absolute path into a worktree cache
   and report the result.
2. **Symbol and pads.** How the four FH12 symbols carry the tabs: one pin or two, their names and electrical
   type, and which pads each maps to.
3. **Counts.** FH12 parts and mounting pads per board: K 62, P 42, JL 10, JR 7, O1, O3 and O5 one each, EL none;
   124 and 248 in all.
4. **Geometry.** For each connector size, the gap from each mounting pad to the nearest contact land and that
   land's net class on each board.
5. **ERC today.** Any marker on the mounting pins, and whether the O boards have an AGND net the pins can join.

## Stage 1, source

- With mounting net `AGND`, every FH12 mounting pin in the variant schematics is on AGND.
- With `none`, the variant tree is byte-identical to the tree before this task.
- The verifier counts the pins: 248 on AGND, 0 elsewhere. A mounting pin on any other net is a failure.
- `link_recheck/check.py` reads the expected mounting net from the netlist. The stored stage 3 record still
  reproduces byte for byte with `none`.

## Stage 2, boards, on new copies

New cache directories with their own hash list. Bases: the D stage 3 K and P copies; the stage 3 JL, JR, O1, O3
and O5 copies with their rule files; the cut EL copy is not touched.

- On each board the mounting pads take AGND. Nothing else changes: no footprint moves, no track, via or zone is
  added, and zones are not refilled in the stored boards.
- Each board differs from its base only in the nets of its mounting pads.

## Acceptance

| Row | Term |
| --- | --- |
| Path fix | `run_sub_s3.sh` reproduces `stage3-tree.sha256` from the durable copies; no variant study script holds an absolute path into a worktree cache |
| Source | 248 mounting pins on AGND, 0 on another net; with `none` the variant tree is byte-identical to the tree before this task |
| ERC | 0 errors on all 8 boards; no warning class that the D stage 2 record does not have; warnings removed are listed |
| Nets | the verifier passes: 62 links, 1,212 positions, 26 pass-throughs, the joint, the retired list, all unchanged |
| Parity | 0 on all 8 boards. Before the pad nets are set, each board shows exactly two items per FH12 (K 124, P 84, JL 20, JR 14, O 2 each, EL 0); that intermediate figure is recorded |
| Boards | against its base, each board differs only in mounting-pad nets; 0 footprints moved; 0 courtyard overlaps; unique UUIDs |
| Link re-check | `link_recheck` on the new copies: geometry, T1 to T3, pads and nets true on 62 of 62; the mounting row reads 248 on AGND; a mutation putting one mounting pad on another net fails |
| DRC | with the rule files in place: no `clearance` item between a mounting pad and a contact land of its own connector; every other new item names a mounting pad and old copper or a zone and is listed as void or as waiting for a refill; all other types keep their counts. Capped counts are named |
| Unconnected | the rise in unconnected items equals the mounting pads not joined by an existing AGND fill, at most 248, listed per board |
| Refill check | on scratch copies with zones refilled: no `shorting_items` or `clearance` item between a mounting pad and a zone fill, or between a mounting pad and anything added since stage 3. A shorting item between a mounting pad and an old track or via is accepted only if the same item pair is in the refilled base report; each is listed against that board's rip-up |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` empty apart from stored hash lines that follow a file this task may change |
| Reproducibility | the DS-287 term |
| Exit | any STOP or failed row exits non-zero |

Output: `scripts/stack/studies/fh12_mount_agnd/` with `stage0.json`, `result.json`, the hash list of the new
copies, a durable copy under `/mnt/project-files/osc-fh12-variant/mount-agnd/`, and a README whose headings state
the results.

Note for the JR pilot, which sets its 14 mounting pads on its board copy only: against this task's JR netlist its
parity reads 0, not 14. The pilot's own record stays as it is.

## STOPs

Return to the design authority with figures.

- A mounting pad lies under 0.20 mm from a contact land of another net, or rule 1 does not cover the pair.
- After a refill on the scratch copy, a mounting pad on AGND shorts to a zone fill, to anything added since stage 3,
  or to old copper in a pair that the refilled base report does not have.
- The symbol cannot put both tabs on AGND without a library change.
- An ERC error; a changed link position, pass-through or joint contact.
- `run_sub_s3.sh` does not reproduce the D stage 3 tree from the durable copies.
- A tracked output changes with the switch off; any lock byte change; a base copy differs from its hash list.
- A missing oracle.

## Focused result check, by the independent reviewer

1. The variant tree with `none` is byte-identical to the tree before this task.
2. 248 pins and 248 pads on AGND by an own count; parity 0 on all 8 boards.
3. Each board differs from its base only in mounting-pad nets.
4. The link re-check passes 62 of 62 and its mounting mutation fails.
5. No tracked study script reads a worktree cache by absolute path.
6. An oracle load of each new board shows every mounting pad on AGND and no item on a net absent from that board's
   netlist.

## NOT RUN, to be listed in the result

- Copper to the mounting pads: each board's routing brief connects them.
- Whether grounding the tabs is right for shielding or for cable strain: no source says; a first-article item.
- The bundle's net field for the tabs: stays UNASSIGNED until adoption.
- Zone refill in the stored boards; routing; rip-up of void copper.
- Anything physical.
- Any refill, DRC count or connectivity figure on P, O1, O3 and O5 as a statement about the design: void copper
  under the tabs joins other nets to AGND until each board's rip-up.

## Revision log

- Revision 1: first brief, DS-304.
- Revision 2: applies DS-305: narrowed refill term and STOP, focused check item 6, one NOT RUN item.
