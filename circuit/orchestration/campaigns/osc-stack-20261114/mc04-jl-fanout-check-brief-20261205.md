# JL fan-out check: classes 1 to 6 on the eight-layer copy (DS-329)

Status: Revision 1, bounded check, no brief review. Runs in the second worktree (wt-b). Limits ASSUMED.
Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft. Nothing is routed
beyond the six short classes, and no result is a candidate.

## Purpose

JR showed that the pins left without a via site decide whether a board can be finished. This check runs the
same six classes on JL and reports its unsited pins by class, cause and block family, so the next ruling can
say whether JL needs the relief JR needs. No part moves.

## Inputs, pinned

| Input | Pin |
| --- | --- |
| JL base | `/mnt/project-files/osc-fh12-variant/eight-layer/boards/` `v8r2-osc-jack-left` (board `4035ce51…`) with rule, project and schematic files, by `eight-layer-r2-boards.sha256` |
| Scripts | `scripts/stack/studies/jr_pilot6/` at this worktree's head: preparation, classes 1 to 6, fan-out with its cause record, 8L handling; copied with the board and paths by argument |
| Critical sets | `scripts/stack/studies/front_replace/metrics.py`, read only |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Board definition | `design/boards/osc-jack-left.json`, read only |
| JR reference figures | `scripts/stack/studies/jr_pilot6/` records: class 6 on eight layers |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

Work copies: `.circuit-cache/jl-fanout-base/` (seeded, checked, never written), `jl-fanout-prep/`,
`jl-fanout-route/`. Output: `scripts/stack/studies/jl_fanout_check/`. Durable copy:
`/mnt/project-files/osc-fh12-variant/jl-fanout-check/`. The diff of the copied scripts against `jr_pilot6` is
recorded, and every change beyond paths and the board name is listed.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`. The slot is shared with the first worktree;
  waiting is expected and is recorded apart from run time.
- `git add` by path only, under the output folder. No force push, no amend.
- Do not edit `design/`, `boards/`, `scripts/pcbgen/`, the variant source, any generator or another study
  folder. No script reads another worktree's cache by path. No package is installed.

## Stage 0, no edits

1. The base against its hash line; tracks and vias (0 expected); mounting pads on AGND; parity 0; every DRC
   error-severity item of the base, listed by type and place.
2. Counts: SMD pins, FH12 connectors and contacts, link contacts by the allocation, native open edges.
3. The critical sets for JL, derived as the pilot derived JR's: bypass pairs (M1), inverting nodes (M2), jack
   and pot nets (M3). For each set say whether it derives, its size, and what is missing if it does not.
4. The neck-down areas the base carries, their layers and count. They are used as they are; the stale source
   list (U2119, U2218) is not regenerated.
5. What the pilot's preparation does on JL: keep-outs trimmed, any replacement area, no-signal areas on the
   plane layers. Anything written for JR only is named.

## Stage 1, preparation

Pilot 6's preparation on the base, with the neck-down areas kept. The board already has eight layers and its
planes, so the 8L transform is not run. After it: 0 parity items and 0 error-severity items.

## Stage 2, classes 1 to 6

Terms as JR pilot 6 on eight layers: FH12 escapes with stub-end vias; bypass; inverting nodes by rungs 1 to 3;
jack and pot nets; local same-face connections; fan-out part by part with rungs a to d for rail and ground pins
and the neck-down stub for signal pins inside an area. A class whose set did not derive at stage 0 is recorded
NOT RUN with the reason and the run goes on.

After every class: DRC 0 parity and 0 error-severity items; earlier copper unchanged; plane areas recorded.
Classes 7 to 9 and the swap pass are not run.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every pin equal before and after; lock byte-equal; from the start commit, `git status` shows changes only under the output folder |
| Placement | 0 footprints moved, rotated or flipped |
| Preparation | 0 parity and 0 error-severity items; rule file byte-equal to the base's |
| Classes 1 to 5 | per class: given, completed, open by cause, process time, or NOT RUN with the reason; FH12 escapes complete of the lands; DRC 0 and 0 after each |
| Fan-out | pins in the set; sited by rung (a, b, c, d, signal, neck-down); unsited by class (Ground, Rails, Signal) and by main cause (own part at share 1.0, own part below 1.0, earlier copper, opposite-face pad, keep-out, node copper) |
| By family | unsited pins per block family and region instance, and the pin roles unsited in at least half of a family's instances |
| Against JR | one table beside JR pilot 6's class 6: pins in the set, sited, unsited by class and cause, per 100 pins; the block families JL shares with JR named |
| Planes | AGND, −12V and +12V one area each after class 6, or each island listed |
| Reproducibility | a second run of class 6 from the board after class 5 is byte-identical (DS-287 terms for DRC) |
| Exit | non-zero on a STOP or a failed Inputs, Placement or Preparation row. Unsited pins and a NOT RUN class are results |
| Durable copy | the boards after classes 5 and 6, records and logs under `/mnt/project-files/osc-fh12-variant/jl-fanout-check/` with a hash list |

Output: `stage0.json`, `prep.json`, `route.json`, `fanout.json`, `result.json`, one picture marking unsited
pins by cause, and a README whose headings state the results. It ends with "How JL's unsited pins compare with
JR's", from the table, with no recommendation.

## STOPs

Return to the design authority with figures.

- The base differs from its hash line, or carries tracks or vias.
- Preparation does not end with 0 error-severity items and 0 parity items. List the items; do not remove them.
- FH12 escapes cannot be completed.
- A class ends with a DRC error-severity or parity item, or changes earlier copper.
- A script needs a change beyond paths and the board name to run on JL. Say which line and why.
- Any lock byte change; a tracked file outside the output folder changes; the oracle is missing.

Not a STOP: a critical set that does not derive (that class is NOT RUN); a pin with no legal rung; the stale
neck-down list.

## NOT RUN, to be listed in the result

- Classes 7 to 9, the swap pass and any open-edge figure for the whole board.
- Placement relief, part shifts and any placement change.
- Neck-down source lists and In6.Cu neck-down areas.
- Any electrical check; the fabricator's review; the dielectric stackup; cost.
- Physical fit and any first article.

## Revision log

- Revision 1: first brief, DS-329.

# JL fan-out check, addendum 1: board data by parameter (DS-330)

Applies to the DS-329 brief. Everything not named here stands.

## Allowed changes

The copied scripts may take from the board's own stage 0 record every value that is board data:

- completeness counts: FH12 lands, link stub-end vias, bypass pairs, inverting nodes, jack and pot nets,
  neck-down areas;
- the preparation's trim map and replacement area: for a board with none, the step does nothing and says so;
- the connector-to-link map and the other stage 0 items, assembled from the board's own stage 0;
- the sheet suffix (`_JL`).

For JL: 400 lands, 116 link stub-end vias, M1 208, M2 47, M3 12, 46 neck-down areas; no trim, no replacement
area; no-signal areas on In1.Cu, In4.Cu and In5.Cu; neck-down areas kept as the base carries them. The
comparison with pilot 5's JR proposals is not run.

Each change is listed in `scripts-diff.json` with file, line, old and new text and reason, classed "board
data" or "other". Routing terms, rungs, clearances, margins, budgets, orders and legality do not change.

## Added acceptance rows

| Row | Term |
| --- | --- |
| Changes | every change classed "board data"; "other" is empty |
| JR regression | the parametrised scripts, given JR's stage 0 values and JR pilot 6's base, reproduce JR pilot 6's stage 1 board and its boards after classes 1 and 2, by hash from its durable list |
| JL preparation | 0 keep-outs trimmed, no replacement area, 46 neck-down areas present, no-signal areas on the three plane layers; 0 parity and 0 error-severity items |

## Added STOPs

- The JR regression gives a different hash. Give the first differing item.
- A needed change is not board data.

## NOT RUN, added

- Any keep-out trim on JL: none applies.

## Addendum 2: exact clearance in class 1 and the AGND lands (DS-332)

Applies to the DS-329 brief with addendum 1. Everything not named here stands.

### Exact clearance in class 1

- In `s2_escapes.py`, a candidate track or via must pass the existing polygon check and, in addition, an exact
  check against the true pad shape (circle, oval, rectangle, rounded rectangle) at the clearance the net
  classes and the rule file give. No margin is added to the exact check. Nothing else in the script changes.
- The change is listed in `scripts-diff.json` as "correctness", apart from "board data", with file, line, old
  and new text.
- JR regression, run again with the filter: the boards after classes 5 and 6 equal JR pilot 6's by hash. A
  difference is a STOP with the first differing item.

### AGND lands

- After the existing ladder fails for an AGND land, one added rung: a stub at land width, 0.30 mm, straight
  out along the land's axis and then at most one bend, at most 4.0 mm long (ASSUMED), to a Ground-class via.
  It keeps 0.20 mm against other lands (rule 2) and the Ground clearance elsewhere. The native DRC is the gate.
- A land still unescaped is listed with reference, pad, position and what blocks each direction. Class 1 is
  then recorded as incomplete with the count, and the run continues with class 2.

### Changed acceptance rows

| Row | Term |
| --- | --- |
| Changes | every change classed "board data" or "correctness"; "other" is empty |
| JR regression | equal by hash with the exact filter in place |
| Class 1 | lands escaped of 400, by rung, with the added rung counted apart; link stub-end vias of 116; unescaped lands listed; DRC 0 parity and 0 error-severity items |

### Changed STOPs

- Removed for this check: "FH12 escapes cannot be completed". Unescaped AGND lands are a listed result.
- Added: the JR regression differs with the filter; class 1 still ends with a DRC error-severity item.

### Added to the README

- "For JL's routing, an FH12 ground contact with no escape is a blocking item", with the lands that remain.

### Order

The heavy slot is shared. JR pilot 7 in the first worktree has priority; this check queues through the guard.

## Addendum 3 (DS-334, 2026-12-05): zero-tolerance filter, rebased JR regression, change classes

Worktree wt-b, on top of `db96f214`. Every board stays an unvalidated draft; nothing is adopted; #318 stays HOLD.
All other terms of Revision 1 and addenda 1 and 2 stand unless changed here.

### 1. Exact filter

- The class 1 exact pad-shape filter is kept as implemented, with no tolerance and no margin change.
- Do not add a tolerance, a switch or a per-board exception.

### 2. JR regression, rebased for this check only

- The hash condition of addendum 2 ("JR boards after classes 5 and 6 equal pilot 6 by hash") is withdrawn.
- Do not rerun JR. Use the existing run of `db96f214` (1,791 s).
- `jr-regression.json` keeps the pilot 6 rows as they are and gains:
  - the reference name "JR with the exact filter" and the hashes of this run for each compared file;
  - the two moved vias with pilot 6 position, new position, nearest pad, exact distance and clearance;
  - per class 1 to 6: items equal to pilot 6, items different, and the reason for each group of differences
    (for example order or identifier only, or geometry); geometry differences are listed item by item;
  - per class 1 to 6: completion counts and native DRC counts beside pilot 6's;
  - open edges after class 6 on the refilled basis, beside pilot 6's figure.
- PASS condition: class 1 differs only in the two vias and their tracks; every class gate 1 to 6 has 0 parity and
  0 errors; every geometry difference in classes 2 to 6 is listed.
- STOP: a geometry difference that cannot be traced to the two vias, or a class completion count below pilot 6's
  without a listed cause.
- The README states that JR pilots 6, 6b and 7 are unchanged, and that the two pilot 6 vias pass the native DRC
  while being 0.47 µm and 0.38 µm under 0.25 mm by the exact measure.

### 3. Change classes in `scripts-diff.json`

| Class | Test | Edits |
| --- | --- | --- |
| board data | value of the board, no method term | 56, plus 5 in `s0r_items.py` |
| correctness | JR output is byte-identical with the edit alone | `s2_padshapes.py` 15, `s2_run.sh` 76 |
| ruled method change | cites the DS row that ruled it | `s2_escapes.py` 79, 138, 155 (DS-332 filter), `s2_escapes.py` 530 and `s2_run.sh` 113 (DS-332 rung and listing) |

- Rename "addendum 2 rule" to "ruled method change". Each such edit names its DS row.
- "Other" stays empty; a non-empty "other" is a STOP.

### 4. KiCad DRC epsilon

- Not a gate. If the oracle slot is free, one query through `scripts/kicad/run.sh` may record the value and where it
  was read. Otherwise the README keeps "NOT VERIFIED" with the reason. Do not state 0.0005 mm as fact.

### 5. JL rerun

- Proceed after sections 2 and 3 are written, in the shared heavy queue behind JR pilot 7.
- Run class 1 with the filter and the AGND rung, then classes 2 to 6, the class 6 tables, the picture and the
  replay, as in Revision 1 and addendum 2.
- Report for class 1: escapes of 400, stub-end vias of 116, AGND lands escaped by the added rung with stub length,
  and each unescaped land with its position and blockers per direction.
- STOPs are unchanged: a signal land without its stub-end via, a native DRC error after any class, or parity.
- The 4.0 mm limit of the added rung stays ASSUMED and is reported with the longest stub used.

### Revision log

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 3 | 2026-12-05 | DS-334: zero-tolerance filter kept; JR regression rebased with an item-level record; three change classes; epsilon query optional; JL rerun released |

## Addendum 4 (DS-335, 2026-12-05): class 2 incomplete is a listed result

Worktree wt-b, on top of `6be767d5`. Every board stays an unvalidated draft; nothing is adopted; #318 stays HOLD.
All other terms of Revision 1 and addenda 1 to 3 stand unless changed here.

### 1. Run term

- In `s2_run.sh`, an incomplete class 2 no longer stops the run. It prints "class 2 INCOMPLETE" with the count,
  writes the open pairs to the class record and continues.
- Class the edit as "ruled method change", citing DS-335. Expected counts: 56 board data, 2 correctness,
  6 ruled method change, plus 5 board data in `s0r_items.py`. "Other" stays empty.
- JR is not rerun. Its class 2 is complete, so the term never fires there.

### 2. STOPs that remain

- A signal land without its stub-end via.
- A native DRC error or a parity item after any class.
- Earlier copper changed by a later class.
- A non-empty "other" change class.

### 3. Restart

- Resume from the board after class 2 if the chain can do so and the board hash equals that of `6be767d5`.
- Otherwise rerun classes 1 and 2 and confirm that both proposals equal those of `6be767d5` by hash. A difference
  is a STOP.
- Then run classes 3 to 6, the class 6 tables, the picture and the replay, as in Revision 1.

### 4. Record for each open M1 pair

| Field | Content |
| --- | --- |
| Pair | capacitor and pin, part and pin, net, face of each |
| Distance | pad to pad, in mm |
| Attempts | each rung tried and what blocked it (reference, net, layer) |
| Plane reach | whether the capacitor pad and the supply pin each still reach their plane separately |
| Later classes | whether class 5, 6 or 8 closes the pair, and by what copper |

### 5. Record for each unescaped AGND land

- Add one line per land: the nearest blocker in each direction, and whether it is class 1 copper of this run or
  fixed hardware (jack pad, part pad).

### 6. Blocking items for JL routing

- The README lists, under one heading, every open M1 pair still open after class 6 and every unescaped FH12 AGND
  land. Each must be closed before JL is called routed. This check does not close them and changes no placement.

### Revision log

| Rev | Date | Change |
| --- | --- | --- |
| Addendum 4 | 2026-12-05 | DS-335: class 2 incomplete becomes a listed result; remaining STOPs restated; records for open M1 pairs and unescaped AGND lands; blocking-item list |
