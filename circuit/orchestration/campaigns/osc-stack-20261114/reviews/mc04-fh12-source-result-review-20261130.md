# MC-04 FH12 source task, stages 1 to 3 (DS-285, DS-286): independent result review

- Reviewed at OSC `19530e4d`; start commit `66905a32`. Brief Revision 3 as amended by DS-286.
- Commits read: `3d818ec6`, `a7551365`, `ba30ea79`, `a1d5b00e`, `83d2d50d`, `19530e4d`.
- Every schematic and board here is an unvalidated draft. Nothing is adopted.
- Method: my own scripts on the run outputs and on a fresh oracle extract of the 16 board copies
  (`extract_k.py` through `scripts/kicad/run.sh`, KiCad 10.0.6). No tracked file was edited except this review.

## Verdict: stages 1 and 2 accepted; stage 3 needs one fix and a re-run before its boards are candidates

Every acceptance row re-derives as recorded, and the two rows the executor returned (switch-off, reproducibility)
are as described. Finding 1 is blocking for the stage 3 board copies only: they hold duplicate UUIDs.

## Findings

| No. | Verdict | Finding |
| --- | --- | --- |
| 1 | blocking (stage 3 boards) | The placed FH12 footprints share UUIDs. K has 62 FH12 footprints with 4 distinct footprint UUIDs; 120 UUID values repeat over 1,708 objects. |
| 2 | should-fix | The pin-order test is separate code but shares the generator's assumptions. It can fail only on misaligned sites. |
| 3 | should-fix | The run scripts cannot fail: a STOP exits 0, the pin-order test is run with `|| true`, and an ERC error raises no STOP. |
| 4 | should-fix | The verifier passes when a pass-through is left undeclared. The count of 26 is the declared count. |
| 5 | should-fix | The reproducibility term needs a DRC comparison that fits KiCad: per-type counts, parity and courtyard items. |
| 6 | should-fix | The FH12 land gap of 0.20 mm against the 0.25 mm `Ground` clearance needs a ruling before K is routed. |
| 7 | note | The `Block` field sync on 36 test points is legitimate. |
| 8 | note | The switch isolates. Three more tracked files changed with the bundle commit, outside the diff path set. |
| 9 | note | The bundle commit keeps UNSOURCED status honest. |
| 10 | note | Copper on the P, EL, O1, O3 and O5 copies is void. |
| 11 | note | The brief's title still reads "Revision 2". |

## 1. Blocking for the stage 3 boards: duplicate UUIDs

- `place_s3.py` builds each part with `pcbnew.FOOTPRINT(proto[name])`. The copy keeps the prototype's UUIDs for
  the footprint and its pads, fields and graphics.
- Counted in the saved board files:

  | Board copy | Repeated UUID values | Objects sharing them | Unmodified copy |
  | --- | --- | --- | --- |
  | K | 120 | 1,708 | 0 |
  | JL | 48 | 480 | 0 |
  | JR | 48 | 336 | 0 |
  | P | 120 | 844 | 0 |
  | EL, O1, O3, O5 | 0 | 0 | 0 |

- KiCad keeps the duplicates on load: my extract of K reads 62 FH12 footprints with 4 distinct UUIDs, one per size.
- No acceptance row tests this, so the rows still pass. A board with repeated UUIDs is not a sound base for routing
  or for any record keyed by UUID.
- Change: give each placed footprint and its children new UUIDs, add a uniqueness check to `s3_check.py`, and
  re-run stage 3. The seeded generator can stay.

## 2. Should-fix: the pin-order test cannot fail on the order

- `pin_order_test.py` does not import `pin_order.py`, and it reads real pad coordinates. That part is independent.
- It takes the K cable entry as the opposite of the link direction and mirrors both ends. Those are the
  generator's own two assumptions. With them, any link whose two sites are aligned gives n + 1 − p.
- The brief asked for the order "derived from … the connector rotations in `link-gate.json`". The link records
  hold no rotation; they hold connector and tail boxes.
- My own check on the stage 3 boards, from the oracle extract:
  - all 124 parts are on B.Cu, and each cable entry points from its connector box to its tail box in the link
    record (49 links from `link-gate.json`, 13 from the DS-269 record);
  - the K connector lies 23.2 to 37.2 mm ahead of the front connector along the front entry, with 0.000 mm
    lateral offset on all 62 links;
  - on all 62 links, each front pad and the K pad at the same lateral coordinate carry the same net, and the
    pairing is n + 1 − p.
- The contact No. 1 reading does not affect this result. Both ends use the same footprint, so the mirror
  relation holds wherever No. 1 is. It affects only which physical contact is called 1.
- Change: derive the entries in the test from the tail boxes, or from the placed boards, and say so in the record.
  The order stays DERIVED on UNSOURCED figures with an ASSUMED cable path.

## 3. Should-fix: a failed run still exits 0

- `variant.py` catches `Stop`, writes it to `result.json` and returns 0.
- `run_variant.sh` runs the pin-order test with `|| true`.
- `variant.py` records ERC errors per board and raises no STOP for them. The brief lists an ERC error as a STOP.
- The recorded run has `stop: null`, 0 ERC errors on 8 boards and 62 of 62, so no failure was hidden this time.
- Change: exit non-zero on a STOP, on a pin-order failure and on any ERC error.

## 4. Should-fix: one gap in the verifier; the rest can fail

Mutation tests on the recorded run (`variant-partition.json`, the netlists and joint view, the master netlist):

| Mutation | Result |
| --- | --- |
| None | passes: 62 links, 124 FH12, 6 sites, 12 placeholders, 0 GH, 26 pass-throughs, 14 retired pairs |
| Two pins swapped in one link's order | fails |
| Straight order on one link | fails |
| Retired list one net short, or one net extra | fails, both |
| A pass-through with one pin missing | fails |
| Two joint contacts swapped on P, declared and in the netlist | fails at the joint, pin n to pin n |
| The same swap in the netlist only | fails at the pin map |
| Board netlists without the joint view | fails |
| **One pass-through removed from the declaration** | **passes** |

- The graph check still proves the net connects, so no open circuit hides here. The pass-through count in the
  record is not checked against the netlists.
- Change: require every net that sits on a board on connector pins only to be a declared pass-through.

## 5. Should-fix: DRC reports differ in order and in the items chosen, not in counts

Comparing the two recorded runs, per board:

- Schematic parity is 0 and `courtyards_overlap` is 0 in both runs on all 8 copies with connectors.
- Per-type counts and unconnected counts are equal in both runs on all 16 reports.
- JL, JR and EL: the violation and unconnected multisets are equal. Only the order differs.
- P (also the unmodified copy), O1, O3 and O5: the unconnected pairs name other endpoints for the same count.
- K and P with connectors: the violation multisets differ inside types that reach the 499 cap.
- The unmodified P copy also differs, so finding 1 is not the cause.
- Change: compare boards, records and tree hashes byte for byte, and compare native DRC by parity items, courtyard
  items and per-type counts. A capped type is a floor.

## 6. Should-fix: the FH12 land gap needs a clearance ruling

- The pads are 0.3 mm wide at 0.5 mm pitch, so the gap is 0.20 mm. The `Ground` class clearance is 0.25 mm.
- Every link has AGND positions beside signals, so the item recurs on every FH12. K reports 499 (capped).
- I did not break down the 222 and 229 `clearance` items on JL and JR, or JR's 14 `items_not_allowed`.
- This is a routing-brief item, not a defect of this task. It needs a rule for FH12 pads or a class change.

## 7. Note: the `Block` field sync is legitimate

- My comparison of each unmodified copy with its connector copy finds 36 field differences, all `Block`, all on
  `TP99…` test points: K 18, JL 6, JR 6, P 6. No other field, value, footprint, pad net or pose differs.
- `Block` names the generated interface sheet page, which renumbers when the connectors change. Updating a field
  from the schematic moves nothing.
- Parity on the remaining parts is a real check: their pad nets are unchanged and still match the variant netlist.

## 8. Note: the switch isolates; the bundle commit changed three more tracked files

- **Defaults.** Read line by line in `a7551365`: every new parameter defaults to the old literal. `gh_header_style`
  passes `in_bom` and `on_board` as `True`, the `Part` defaults. The relative sheet path in `export_netlist`
  resolves to the old string. I found no behaviour change with the defaults.
- **Own run.** `project_boards.main` with its defaults, written to a scratch root, gives all 10 boards'
  schematics, sheets, library tables and the token report byte-identical to the tracked files.
- **Diff.** `git diff 66905a32 -- boards schematic design symbols footprints` shows one changed line: the
  `project_boards.py` hash in `instrument-readiness.json`. The lock (`297300b0…`) and `link-gate.json`
  (`793b7f19…`) are unchanged. `git status` is clean.
- **Outside the path set.** `circuit/generated/preflight.json`, `circuit/publication/selection.json` and
  `doc/src/content/docs/components/index.mdx` changed: sources 211 to 213, facts 932 to 938. `selected` stays
  178, so the FH12 records stay unpublished. The record should list these three files.
- **Switch.** It is the `--variant` and `--stage3` arguments. No environment variable selects it.
- `pnpm circuit:check` passes on my run. The schgen tests give 75 of 76 on my run; the failing
  `test_rail_options` and its inputs are untouched by the task's commits.

## 9. Note: the bundle commit is honest

- The four contact No. 1 facts are `PROJECT_STATE`, `UNVERIFIED`, `UNSOURCED`, and say that the catalogue prints
  "No.1 contact" only for the vertical type and that the bottom-contact reading is a project reading.
- The LX drawing is cited on the 8 and 14 circuit records as "cited for this count, not drawn for it".
- It is its own commit before the generator work, as the brief asked.

## 10. Note: the stage 3 board row re-derives

| Board | Footprints | GH removed = list | FH12 added | Moved | Overlaps |
| --- | --- | --- | --- | --- | --- |
| K | 3677 to 3739 | 0; none of 196 present | 62 | 0 | 0 |
| JL | 1081 to 1060 | 31, yes | 10 | 0 | 0 |
| JR | 1027 to 1004 | 30, yes | 7 | 0 | 0 |
| P | 454 to 369 | 127, yes | 42 | 0 | 0 |
| EL | 221 to 215 | 6, yes | 0 | 0 | 0 |
| O1, O3, O5 | 3 to 2 each | 2, yes | 1 each | 0 | 0 |

- Totals: 200 removed, 124 added. Overlaps are FH12 courtyards against every same-face courtyard, bare outlines.
- All 200 harnesses have a disposition (186, 4, 6, 4). No harness signal net lacks a variant connector unless it is
  on the retired list.
- The FH12 pads land on old tracks on P, O1, O3 and O5, and removed headers leave open tracks on P and EL. That
  copper is void, as the README says.

## 11. Note: brief title

The first line of the brief reads "Revision 2"; the status line and log say Revision 3.

## NOT RUN

| Check | Reason |
| --- | --- |
| `regen-all.sh --check` | It rewrites tracked files in a worktree another session may be using. The executor's log shows exit 0 after `19530e4d`. |
| A second full stage 2 or stage 3 run | The recorded pair of runs was compared instead. |
| The schgen tests at the start commit | Would need a checkout of `66905a32`. |
| The durable copy under `/mnt/project-files/osc-fh12-variant/stage3/` | Not compared with the cache copies. |
| Board ERC re-run | The recorded native receipts were read. |
| Routing, zone refill, link re-check, physical contact numbering | Outside this task, as the brief lists. |
