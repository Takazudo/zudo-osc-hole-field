# FH12 source task brief (DS-248 step 6, DS-283), Revision 2

Status: Revision 3 after the stage 0 report (9ab6fbfd) and the Revision 2 recheck (e856817b). Stage 2 may start. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Principle

The links enter the sources as a variant behind a switch that is off by default. With the switch off, every tracked output is byte-identical. This keeps the flat-link stack unadopted while making it checkable.

## Start

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only.
- Record the commit at which the task starts. It is the diff base for the switch-off term.

## Conditions that keep the project rules

- The candidate tree stays in an ignored directory.
- The FH12 records stay unpublished while the switch is off.
- Generator edits are committed after a tracked regeneration.

## Stage 0, inventory, no edits

Confirm the producer chain the review read:

| Output | Producer |
| --- | --- |
| `partition.json` connectors and harnesses | `scripts/checks/connector_packing35.py`, then `scripts/checks/partition35.py` |
| Board schematics `boards/<id>/` | `scripts/schgen/project_boards.py` |
| Board netlists and `design/reports/board-projection.json` | `scripts/schgen/verify_cross_board.py --export` |
| `design/reports/board-erc.json` | `scripts/schgen/check_board_erc.py` |
| `design/stack/geometry/links/link-gate.json` | `scripts/stack/geometry/links_gate.py` (not in `regen-all.sh`) |

If the chain differs in a way that prevents the switch below, STOP.

Also report, and return to the design authority before stage 2:

- every GH harness with an end on K, its nets, and whether K run 2h has a header for it (it has none);
- what the rail contacts on the six EL-to-K harnesses feed, and any other rail path to EL;
- whether the rigid EL-to-P joint exists in the sources as connector parts, with its contact count;
- where the O2 and O4 `OCT_SELECTED` nets are meant to cross.

Stage 0 and stage 1 may run. Stage 2 waits for the ruling on this report.

## Stage 1, evidence first

Add the No. 1 contact fact for the FH12 to the owner bundle `component-hirose-fh12-0-5sh`, and cite the generic LX same-side cable drawing on the 8 and 14 circuit records, under `circuit/WORKFLOW.md`. This is its own commit, before the generator work. Facts from LCSC-hosted copies stay UNSOURCED under the bundle's contract.

All four FH12 symbols and footprints (8, 14, 26 and 40 circuits) already exist. Nothing is added to the libraries.

## Stage 2, sources under the switch

**Switch point.** `project_boards.project(partition=...)` is fed a variant partition built in memory from `partition.json`, the allocation candidate and the GH disposition list. The partition producers get no switch. The switch is an explicit argument, never an environment variable.

**Parameters that default to today's value.** Each hard-coded item takes a parameter:

- `interface_family` and `main` in `project_boards.py`: connector symbol and footprint family, and the symbols loaded;
- `main`: the output root;
- `verify_cross_board.export_netlist`: the output directory and the header record it reads;
- `check_board_erc.py`: the report path and the header reference pattern.

**Candidate tree.** An ignored directory at the same depth as `boards/<id>/`, so the `${KIPRJMOD}/../../` library paths resolve.

**Content of the variant:**

1. **Links.** For each of the 62 populated links, one FH12 part on each of its two boards, with the pin map from `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json`. Spares go to AGND at both ends (DS-77).
2. **Pin order across the cable.** For each link, state how each pin at one end meets its pin at the other. It is derived from the No. 1 contact fact, the footprint's pad 1 position, the connector rotations in `link-gate.json`, and the same-side cable on the ruled path (DS-61). Every link's order is marked DERIVED on UNSOURCED figures with an ASSUMED cable path. None is SOURCED.
3. **Pin-order test.** A script derives the order for all 62 links independently of the generator's mapping and compares the two.
4. **Pass-throughs.** Two classes, both as nets that join two connectors on the board they cross:
   - on K, the 8 JL-to-P nets, joining the two K connectors of each pair;
   - on P, the EL pass-through: the 12 `NOT_FALL` / `NOT_RISE` nets and the 6 `ENV_BUFFER` nets, joining their
     positions on P-K-P-L01.01.02, L01.02.01 and L03.01 to the EL-to-P joint.
5. **EL-to-P joint.** A logical rigid joint of six 2x4 sites, with the pin maps of `EL-P-E1` to `EL-P-E6` in
   `design/stack/geometry/stack-candidate.json`: 48 contacts, of which 18 signal, 12 AGND and 18 rail. On EL and on
   P each site is drawn with a placeholder symbol that has no footprint and is excluded from the board. The symbol
   lives only in the candidate tree. It is labelled "joint placeholder; parts per DS-14 and DS-28; no footprint".
   EL takes +12V, −12V and +5V through the joint's rail contacts.
6. **Verifier.** The variant run of `verify_cross_board` takes three classes: FH12 links with the per-link pin
   order; pass-throughs; and the rigid joint, checked pin n to pin n from the stack record. It also takes a
   "retired" list (item 7), checked as exactly that list.
7. **GH parts and retired boards.** All 200 GH harnesses leave the variant; none is kept. Each gets one disposition:
   - replaced by a named link (JL, JR, P, O1, O3, O5 harnesses);
   - replaced by the K pass-through links (JL-P-1 to JL-P-4);
   - replaced by the P pass-through and the joint (EL-E1 to EL-E6: signals by the pass-through, rails and AGND by
     the joint);
   - retired (K-O2-1, K-O2-2, K-O4-1, K-O4-2), with boards O2 and O4 left out of the variant under DS-02 and DS-40.
   The retired list names the 14 harness nets. `OSC_OCT0` to `OSC_OCT5` keep their O1, O3 and O5 branches.
   `/O2/OCT_SELECTED` and `/O4/OCT_SELECTED` stay on K with an open end, listed as "waiting for the SUB toggle
   source task". The four `SUB_SEL` positions on P-K-P-L08 stay labelled spares.
8. **Gate.** The allocation becomes the variant's gate file. The tracked `link-gate.json` is untouched.
9. **Regenerate** the variant into the candidate tree and run board ERC on it.

**Link P-K-P-L01.01.02.** It stays populated. All 62 links are populated; no site pair is reserved empty. The
allocation candidate is revised first: the 18 P positions return from spares to their nets, and the 4 `SUB_SEL`
positions stay spares.

**Checkpoint.** Stage 2 results are recorded before stage 3 starts. No ruling is needed unless a STOP fires.

## Stage 3, connectors on copies of the candidates

On copies of K run 2h, JL, JR, P, EL, O1, O3 and O5:

- place each FH12 footprint at its site (`link-gate.json`, `link-resite-run2e.json`, and the seven 1.4 mm P shifts of DS-269);
- remove every GH header, on every one of these boards;
- place nothing for the joint: its placeholders are excluded from the board;
- assign nets from the variant netlist.

## Acceptance

| Item | Term |
| --- | --- |
| Switch off | After the edits are committed: `regen-all.sh --check` passes; `git status --porcelain` is empty, untracked files included; the `link-gate.json` hash is unchanged. `git diff <start commit> -- boards schematic design symbols footprints` shows only the stored source hash of each edited generator file in `design/reports/instrument-readiness.json`; each such line is listed. No board, schematic, netlist, symbol or footprint output differs |
| Board ERC on the variant | 0 errors; warnings compared per board with `design/reports/board-erc.json`, each new one listed, the two open `OCT_SELECTED` ends among them |
| Nets | The variant cross-board check passes against the master netlist for links, pass-throughs and the joint. The only differences are the retired list, matched exactly. ERC alone does not satisfy this row |
| Pin order | The independent test agrees with the generator on all 62 links |
| Allocation | No net in the allocation disagrees with the regenerated variant netlist; no position carries two nets |
| Counts | 62 links populated (124 FH12 parts); 6 joint sites (12 placeholders); 0 GH headers and 0 GH harnesses; boards O2 and O4 absent. The variant's counts are stated and checked against the verifier |
| GH disposition | All 200 harnesses listed, each with one of the four dispositions |
| Boards with connectors | Schematic parity 0 on every board, EL included, with the joint placeholders excluded from the board; 0 courtyard overlaps; no existing footprint moved; the removed set equals the GH header list exactly; lock byte-equal |
| Tests | No `scripts/schgen` unit test that passes at the start commit fails; `pnpm circuit:check` passes. A test that already fails at the start commit is named as pre-existing and is not counted as a pass |
| Reproducibility | Two byte-identical runs. In a native ERC or DRC report the single run-date line is left out of the comparison, and nothing else |

## STOP, return to the design authority

- The switch cannot be isolated at the board projection.
- A symbol or footprint pin count or pad numbering disagrees with the owner bundle.
- The pin-order test fails on any link.
- The variant cross-board check against the master netlist fails.
- A link's two connector orientations cannot take a same-side cable on the ruled path.
- A net in the allocation disagrees with the regenerated variant netlist.
- An FH12 courtyard overlaps a fixed part or a placed part.
- An ERC error that the variant cannot clear.
- A GH harness carries a signal net that no link or pass-through carries and that is not on the retired list.
- A GH rail or AGND contact has no path through the joint.
- One net between the same two boards rides two different links or pass-throughs.
- The `EL-P-E1` to `EL-P-E6` pin maps in `stack-candidate.json` are missing, or disagree with the allocation candidate.

## Effect on the candidates

K run 2h, JL, JR and P stay the placement candidates. The copies with connectors are new candidates built on them; "byte-equal to run 2h" becomes "no existing footprint moved".

## Open design item, reported, not changed here

The K pass-through pairs span 123.0 and 151.3 mm between K sites. Eight buffered signals crossing K that far is a question for the K routing brief.

## NOT RUN after this task

- Routing, including the pass-through tracks, and zone refill.
- The step 7 link re-check.
- A physical check of contact numbering and cable orientation on a first article. The pin order is DERIVED on paper only.
- Lead trimming and physical fit.
- Real parts for the EL-to-P joint: owner bundles, symbols, footprints and the physical pin numbering between
  socket and stacker. EL and the P tab cannot be placed or routed until that task is done.
- The SUB toggle circuit in the schematic source. The two `OCT_SELECTED` ends stay open until then.
- Rail current and voltage drop on the EL-to-P path. Only the record's planning figure exists.

## Reviews

A focused recheck of this revision before any generator is edited. An independent result review after the run.

## Revision log

- Revision 1 (SHA-256 `1e23e068cb9697de1b9463f9ada89aa61070ca7ffec3a08ed8c402e625a6f8cb`): first brief, DS-283.
- Revision 2: applies the brief review at 2280fb29, findings 1 to 11. GH STOP reworded and kept harnesses named (1, 10). Add-symbols step deleted (2). Switch point, parameters and candidate tree named (3). Variant verifier with pin order and a pass-through class (4). Contact fact added to the bundle first, pin order marked DERIVED, independent test (5). Board ERC baseline corrected (6). Switch-off term tightened (7). Four STOPs added and the Nets, footprint and Counts terms tightened (8). Reason for the unpopulated P link taken from the EL-to-K record (9). Rule conditions stated (11). EL pass-through through P kept and added to the variant; DS-283 item 3 withdrawn; 62 links; stage 0 report on EL rails, the EL-to-P joint and O2/O4 returns before stage 2 (history record 440d1cde).
- Revision 3: EL-to-P joint as a logical joint with placeholders and no footprint; EL rails through the joint; O2 and O4 retired in the variant; all 200 GH harnesses leave; EL added to stage 3; STOPs reworded (recheck N1 to N7, stage 0 report 9ab6fbfd).
- Revision 3, amended at the stage 2 checkpoint (a1d5b00e): provenance hash line allowed in the switch-off diff; tests and reproducibility terms stated against the start commit and the report date line (DS-286).
