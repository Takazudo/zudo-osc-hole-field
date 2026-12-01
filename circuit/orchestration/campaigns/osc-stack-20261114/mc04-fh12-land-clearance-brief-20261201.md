# FH12 land clearance rule and DRC breakdown (DS-287), Revision 1

Status: Revision 1, for independent brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic
and PCB here is an unvalidated draft.

## Principle

FH12 lands are 0.3 mm wide at 0.5 mm pitch, so two lands of one connector are 0.20 mm apart. The `Ground` class asks
0.25 mm, and every link has AGND beside signals. The rule allows 0.20 mm between two pads of one FH12 footprint and
nowhere else. It exists only in the variant, behind the variant switch. It is written only after a retained record
shows the fabricator's minimum copper spacing.

## Precondition

The focused check of the stage 3 re-run (51527c93) has passed. Otherwise do not start.

## Start

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit. It is the diff base for the switch-off term.

## No outward action

No contact with a fabricator or supplier, no quote, no order, no web form. Reading a retained file in this
repository or in circuit-dev-resources is allowed. If the record is not retained, STOP; the owner downloads it.

## Stage 0, inventory, no edits

Report all four, then continue to stage 1. Stage 2 waits for the design authority's reading of this report.

1. **Rule producer.** Find what writes each board's `.kicad_dru` and the net classes in its `.kicad_pro`
   (`Ground` clearance 0.25 mm). Candidates: `scripts/pcbgen/neckdown_areas.py`, `control_project_source.py`,
   `peripheral_project_source.py`, `generate_core_ground_feasibility.py`. Name the producer per board, or say that
   a file is not generated.
2. **Rule files of the stage 3 copies.** Say where each copy's `.kicad_pro` and `.kicad_dru` come from and give
   their hashes against the tracked files.
3. **Fabricator record.** Search this repository and circuit-dev-resources (README inventory first) for a retained
   fabricator capability document. It must give minimum copper spacing for this stack: layer count, copper weight,
   outer layers. Give path, SHA-256, page and the figure. Also read the minimum solder-mask web if it is there.
   The comment in `osc-core.kicad_dru` ("within standard 6-layer fabrication capability") is not a source.
4. **Rule expression.** In the oracle, find how KiCad 10.0.6 states "two pads of the same footprint". If it cannot,
   the fallback is one rule per FH12 reference, generated from the variant netlist (124 rules).

## Stage 1, DRC breakdown, read only

On the stage 3 DRC reports, variant copy against unmodified copy, per board.

| Board | Items | Break down by |
| --- | --- | --- |
| K | `clearance`, at least 499 (capped) | own geometric count of same-footprint FH12 pad pairs under 0.25 mm with a `Ground` class net; every listed item that is not such a pair |
| JL | 222 `clearance` | kind of pair, net classes, actual and required clearance, new or already in the unmodified copy |
| JR | 229 `clearance` | the same |
| JR | 14 `items_not_allowed` | rule area or keep-out by name, the item, its owner part, new or already present |
| P, O1, O3, O5 | `clearance` and `shorting_items` at FH12 pads | pad against void old copper, named as such |

Kinds of pair: two pads of one FH12; pads of two FH12 footprints; FH12 pad against an old track or via; FH12 pad
against a zone; no FH12 item. A capped type is a floor and is said to be one.

Also report, as figures and not as a rule:

- The straight escape from an FH12 land: a track up to 0.3 mm wide on the land's axis lies 0.20 mm from the
  neighbour land. Count the positions where a `Ground` class net sits beside another net, per board.
- The solder-mask web between two lands with the footprint's mask expansion, against the record's minimum.

## Stage 2, the rule, after the ruling on stage 0

- The fabricator's minimum outer-layer copper spacing must be at most 0.20 mm in the retained record. Record the
  figure, the margin and the conditions it is given for.
- Rule value: 0.20 mm clearance. Scope: both items are pads, and both belong to the same FH12 footprint.
- It does not cover: pads of two different FH12 footprints, a pad against a track, via or zone, any other
  footprint, hole clearance, edge clearance.
- Place: the variant study writes it into the rule file of each stage 3 copy that carries FH12 parts. The existing
  rule text of that file stays byte-equal ahead of it. No tracked `.kicad_dru`, `.kicad_pro` or generator output
  changes. If the stage 0 producer must be edited to do this, STOP.
- The rule text carries a one-line comment: the land gap, the footprint source, and the path and hash of the
  fabricator record.
- The switch is the existing `--variant` / `--stage3` argument. No environment variable.

## Acceptance

| Row | Term |
| --- | --- |
| Record | fabricator minimum spacing cited with path, SHA-256, page and conditions; at most 0.20 mm |
| Rule effect | 0 `clearance` items between two pads of one FH12 on every board |
| Nothing else relaxed | every other DRC type keeps its count on every board; `clearance` falls by exactly the stage 1 count of same-footprint pairs. On K, where the type is capped, every remaining item is listed and none is a same-footprint pair |
| Negative tests | on scratch copies: two FH12 footprints with lands 0.20 mm apart; a `Ground` track 0.20 mm from an FH12 land; a non-FH12 pad pair at 0.20 mm. Each is still reported |
| Parity and courtyards | schematic parity 0 and 0 courtyard overlaps, as stage 3 |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` empty apart from the stored generator source-hash line allowed by DS-286; `regen-all.sh --check` passes |
| Boards | board files of the stage 3 copies byte-equal to 51527c93; only rule files differ |
| Reproducibility | the DS-287 term: files byte-identical; native DRC by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor |
| Exit | any STOP or failed row exits non-zero |
| Breakdown | the stage 1 tables for K, JL, JR and JR's 14 items, each item with a kind |

Output: `scripts/stack/studies/fh12_land_clearance/` with `breakdown.json`, `result.json` and a README whose
headings state the results.

## STOPs

Return to the design authority with figures.

- No retained fabricator record, or one that does not cover this stack.
- A recorded minimum spacing above 0.20 mm.
- The oracle measures a land gap under 0.20 mm. Do not lower the rule value.
- The rule cannot be scoped to one footprint, by expression or by per-reference rules.
- The rule changes the count of any other DRC type, or a negative test passes.
- A tracked rule file or generator output would have to change.
- A JL or JR `clearance` item, or a JR `items_not_allowed` item, that is new and does not involve an FH12 pad or
  void copper.
- Any change to a board file, to the lock, or to `link-gate.json`.
- A missing oracle.

## NOT RUN, to be listed in the result

- A track-to-land or zone-to-land rule for FH12 escapes. Stage 1 gives the figures; the design authority rules
  with the routing briefs.
- Rip-up of void copper on P, EL, O1, O3 and O5.
- Routing and zone refill.
- A fabricator's review of the board, and any quote or order.
- Solder bridging between lands in assembly; the mask web is a figure only.
- Physical fit of the FH12 on its lands.
