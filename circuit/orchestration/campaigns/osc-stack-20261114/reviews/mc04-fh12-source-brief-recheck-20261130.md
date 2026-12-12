# MC-04 FH12 source brief Revision 2 (DS-284): focused recheck

- Rechecked at OSC `6502eb7a`, read only. No source was edited and no generator was run.
- Brief Revision 2 sha256 `2a16a66020ad19e11df0940f3db9e33d464e5557fa52c225ce8a7884f380f80c`.
- Scope: findings 1 to 8 of `mc04-fh12-source-brief-review-20261130.md` (2280fb29), and the new EL pass-through parts.

## Verdict: findings 1 to 8 are applied; the EL pass-through parts need changes before stage 2

Stage 0 and stage 1 can run as written, because they edit no generator. Finding N1 is blocking for stage 2.
N2 to N5 should be fixed in the brief with it. N6 and N7 are notes.

## Findings 1 to 8 of the first review

| No. | Verdict | Evidence in Revision 2 |
| --- | --- | --- |
| 1 | applied | STOP list, items 3 and 4, use the wording asked for. See N3 for a new case it meets. |
| 2 | applied | Stage 1: "All four FH12 symbols and footprints already exist. Nothing is added." |
| 3 | applied | Switch point, four parameters, explicit argument and an ignored candidate tree at the depth of `boards/<id>/` are named. |
| 4 | applied | Stage 2 item 5: per-link pin order and a pass-through class; today's rule stays for GH. |
| 5 | applied | Bundle fact and LX citation come first, in their own commit; pin order is marked DERIVED; the test is independent. |
| 6 | applied | Board ERC is compared per board with `design/reports/board-erc.json`. |
| 7 | applied | `--check` after commit, empty `git status --porcelain`, a diff against the recorded start commit, and the gate hash. |
| 8 | applied | Four STOPs added; the Nets row names the cross-board check; removed set and counts are stated. |

## New parts: EL pass-through

| No. | Verdict | Finding |
| --- | --- | --- |
| N1 | blocking for stage 2 | The EL-to-P joint exists only as stack geometry. It has no part in the schematic sources or libraries, so its STOP either fires by construction or passes with nothing to place. |
| N2 | should-fix | Stage 3 places no joint connector on P and leaves EL out. Parity on P then fails by construction, and EL is not checked at all. |
| N3 | should-fix | STOP 3 fires on the rails of the EL-to-K harnesses once they are marked "replaced". |
| N4 | should-fix | The revised allocation fails its own rule: the 18 nets are not on P's netlist, and the tool does not read EL. |
| N5 | should-fix | The joint's own pin order is covered by no test. A swapped joint map would pass. |
| N6 | note | The record already answers the stage 0 rail question: each joint site carries all three rails. |
| N7 | note | STOP 12 fires for every harness "kept" with an end on K. That is sound, but it means "kept" is not an available ruling for O2, O4 or the EL rails. |

### N1. Blocking for stage 2: the joint has no part to put in the variant

- `design/stack/geometry/stack-candidate.json` has pairs `EL-P-E1` to `EL-P-E6`: 8 positions in 2 rows per site,
  with the pin map `ENV_BUFFER`, AGND, AGND, `NOT_RISE`, `NOT_FALL`, +12V, −12V, +5V. Six sites give 18 signal
  positions, which is enough for the 18 nets.
- The parts are a CLT-104 socket on EL and a double-row TW-SM stacker on the P tab (DS-14, DS-28). Their land
  patterns are in `design/stack/connectors/land-patterns.json` (`clt-d-2x4`, `tw-sm-d-2x4`).
- `design/partition/partition.json` has no EL-to-P connector or harness. `symbols/zudo-osc-hole-field.kicad_sym`
  and the footprint library hold no CLT or TW-SM part. No owner bundle exists for either.
- So STOP 11 ("not in the sources") depends on what "sources" means. If it means the schematic sources, it fires
  by construction. If the stack record counts, it passes, and the variant still has no symbol or footprint for the
  joint.
- Change: say which reading holds. If the joint is to be in the variant, name its symbol, footprint and owner
  bundle work under `circuit/WORKFLOW.md` as a stage 1 item, and add "library files for the joint" to the
  allowed tracked changes in the switch-off row. Otherwise model the joint in the variant partition only, and
  record its parts as NOT RUN.

### N2. Should-fix: stage 3 does not cover the joint or EL

- Stage 3 lists copies of K run 2h, JL, JR, P, O1, O3 and O5. EL is not listed.
- With the pass-through, P's variant schematic gains six joint connectors, and EL's six GH headers
  (`EL-E1-EL` to `EL-E6-EL`) become "replaced".
- "Schematic parity 0" on P then fails by construction, because no step places the joint parts. EL's parity and
  header removal are not checked.
- Change: either place the joint parts on P and add EL to stage 3, or state that parity on P excludes the six
  joint references by name, and list EL under NOT RUN.

### N3. Should-fix: STOP 3 fires on the rails

- Stage 2 item 6 marks the six EL-to-K harnesses "replaced" for their 18 signal nets.
- Each of their headers also carries +12V, −12V and +5V (6 contacts each per end). No link carries a rail.
- STOP 3 reads "a GH part marked replaced carries a net that no link carries". It fires on these rails.
- Change: "…carries a signal net that no link or pass-through carries", with rails following the stage 0 ruling.

### N4. Should-fix: the allocation rule has no class for a net that passes through P

- `alloc_282.py` reads the netlists of JL, JR, P, K, O1, O3 and O5. A net crosses a joint when it is on that front
  board and on K. The only pass-through class is "on JL and on P and not on K".
- The 18 nets are on K and EL and not on P. Returning them to P positions makes them `not_crossing` under that
  rule, or stops the run where "a net ends must agree".
- The Allocation row then compares with the variant netlist, which the same allocation produced. That check
  cannot fail for these nets.
- Change: add a class "on K and on EL, carried through P", read EL's netlist, and check the 18 positions against
  the stack record's `P-K-E1` to `P-K-E6` pin maps or the master netlist, not against the variant's own output.

### N5. Should-fix: the joint's pin order is untested

- The pin-order test covers the 62 FH12 links only.
- The nets on P join a link position to a joint contact, and the joint mates a socket to a stacker across two rows.
- Change: add the six joint sites to the pin-order test with the `EL-P` pin map as reference, or mark the joint
  order ASSUMED and list it under NOT RUN.

### N6. Note: the rail path to EL is on record

The `EL-P` pairs carry +12V, −12V and +5V at every site, and the note reads "all three rails per site (DA-01 D3)".
DS-17 has EL fed from P. Stage 0 can cite this.

### N7. Note: "kept" is not available for a harness with an end on K

The brief states that K run 2h has no GH header; I did not re-read the K board for this. If so, STOP 12 and the GH
row reject any "kept" harness that ends on K. The K-to-O2 and K-to-O4 harnesses and the EL rails therefore need a
path from the ruling, not a "kept" mark. Today's front candidates do carry GH headers (JL 31, JR 30, P 127).

## Checked and found sound

- **Counts.** Today's 400 headers, 200 harnesses and 1910 contacts match `partition.json` `counts`.
- **Spares.** 22 spares less the 18 returned positions leaves the 4 `SUB_SEL` spares.
- **`ENV_BUFFER` on two links.** It rides a JR link and a P link from K. These are different board pairs, so
  STOP 4 does not fire.
- **Stage order.** Stage 2 waits for the ruling on the stage 0 report, so no generator is edited before it.

## NOT RUN

| Check | Reason |
| --- | --- |
| Any generator, allocation run or ERC | The request was read only. |
| GH headers on K run 2h | Taken from the brief and DS-284. |
| The rest of Revision 2 | Outside the focused scope. |
