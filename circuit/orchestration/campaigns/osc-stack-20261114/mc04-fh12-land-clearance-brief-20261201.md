# FH12 land clearance rule and DRC breakdown (DS-287), Revision 2

Status: Revision 2 after the brief review (0f215083). The focused check passed (769a1aad). Stages 0 and 1 may run. Stage 2 waits for a retained rigid-board fabricator record and for the design authority's reading of the stage 0 and 1 report. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Principle

FH12 lands are 0.3 mm wide at 0.5 mm pitch, so two lands of one connector are 0.20 mm apart. The class clearances
differ by board. K, JL, JR, O1, O3 and O5 have Default 0.20 mm and `Ground` 0.25 mm, so a pair fails there when one
net is in the `Ground` or `Rails` class. P and EL have Default 0.25 mm, so on P every neighbouring pair with two
nets fails. The rule allows 0.20 mm between two pads of one FH12 footprint and nowhere else. It exists only in the
variant, behind the variant switch. It is written only after a retained record shows the fabricator's minimum
copper spacing.

## Precondition

The focused check of the stage 3 re-run (51527c93) passed at 769a1aad. The precondition is met.

## Start

- `bash scripts/checks/regen-all.sh` and `pnpm circuit:check` are run once by the coordinator before this task
  and the link re-check start. Stages 0 and 1 do not run `regen-all.sh`.
- Stage 2 starts after the link re-check has finished, with its own `regen-all.sh`. In a second worktree the
  ignored copies come from the durable copy, checked against `boards.sha256`.
- `pnpm circuit:check` at the end of stage 1 and of stage 2.
- Do not run `run_s3.sh` in stages 0 and 1. Read the existing stage 3 copies and DRC reports, each board, rule
  and project file equal to its entry in `boards.sha256` of `/mnt/project-files/osc-fh12-variant/stage3/`.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit. It is the diff base for the switch-off term.
- Commit only paths under `scripts/stack/studies/fh12_land_clearance/`, and in stage 2 the variant study.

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
   their hashes against the tracked files. K, JL, JR and P copies have a `.kicad_dru`; EL, O1, O3 and O5 have none. Report `rules.min_clearance` of each project file (the brief review read 0.0 in every copy).
3. **Fabricator record.** Search this repository and circuit-dev-resources (README inventory first) for a retained
   fabricator capability document. It must give minimum copper spacing for this stack: layer count, copper weight,
   outer layers. Give path, SHA-256, page and the figure. Also read the minimum solder-mask web if it is there.
   The comment in `osc-core.kicad_dru` ("within standard 6-layer fabrication capability") is not a source.
   The brief review found only
   `distributor-captures/jlcpcb-web/zudo-osc-hole-field-da-03-20261114/jlcpcb-flex-pcb-capabilities.html`. It is for
   flexible boards and does not count. If no rigid multilayer record is retained, say so, finish stage 1, and STOP
   before stage 2.
4. **Rule expression.** In the oracle, find how KiCad 10.0.6 states "two pads of the same footprint". If it cannot,
   the fallback is one rule per FH12 reference, generated from the variant netlist (124 rules).

## Stage 1, DRC breakdown, read only

On the stage 3 DRC reports, variant copy against unmodified copy, per board.

| Board | Items | Break down by |
| --- | --- | --- |
| K | `clearance`, at least 499 (capped) | own geometric count of same-footprint FH12 pad pairs under the clearance of their net classes on K; every listed item that is not such a pair |
| P | `clearance`, at least 499 (capped) | the same, against P's class clearances (Default 0.25 mm) |
| JL | 222 `clearance` | kind of pair, net classes, actual and required clearance, new or already in the unmodified copy |
| JR | 229 `clearance` | the same |
| JR | 14 `items_not_allowed` | rule area or keep-out by name, the item, its owner part, new or already present |
| P, O1, O3, O5 | `clearance` and `shorting_items` at FH12 pads against old copper | pad against void old copper, named as such |

Kinds of pair: two pads of one FH12; pads of two FH12 footprints; FH12 pad against an old track or via; FH12 pad
against a zone; no FH12 item. A capped type is a floor and is said to be one.

Same-footprint pairs are counted against each board's own class clearances, per board and per class pair. They are not counted against `Ground` alone.

Also report, as figures and not as a rule:

- The straight escape from an FH12 land: a track up to 0.3 mm wide on the land's axis lies 0.20 mm from the
  neighbour land. Count, per board, the positions where the class clearance between a land's net and its neighbour's net is above 0.20 mm.
- The solder-mask web between two lands with the footprint's mask expansion, against the record's minimum.

## Stage 2, the rule, after the ruling on stage 0

- The fabricator's minimum outer-layer copper spacing must be at most 0.20 mm in the retained record. Record the
  figure, the margin and the conditions it is given for.
- Rule value: 0.20 mm clearance. Scope: both items are pads, and both belong to the same FH12 footprint.
- It does not cover: pads of two different FH12 footprints, a pad against a track, via or zone, any other
  footprint, hole clearance, edge clearance.
- Place: the variant study writes it into the rule file of each stage 3 copy that carries FH12 parts. The existing
  rule text of that file stays byte-equal ahead of it. No tracked `.kicad_dru`, `.kicad_pro` or generator output
  changes. If the stage 0 producer must be edited to do this, STOP. For O1, O3 and O5 the study creates the rule file. EL has no FH12 part and gets none.
- The rule text carries a one-line comment: the land gap, the footprint source, and the path and hash of the
  fabricator record.
- The switch is the existing `--variant` / `--stage3` argument. No environment variable.

## Acceptance

| Row | Term |
| --- | --- |
| Record | fabricator minimum spacing cited with path, SHA-256, page and conditions; at most 0.20 mm |
| Rule effect | 0 `clearance` items between two pads of one FH12 on every board |
| Nothing else relaxed | every other DRC type keeps its count on every board. Where `clearance` is uncapped before and after (JL, JR, O1, O3, O5), it falls by exactly the stage 1 count of same-footprint pairs. Where it is capped before or after (K and P), every remaining item is listed and none is a same-footprint pair |
| Negative tests | on scratch copies of K, each pairing a `Ground` class net with a net of another class: lands of two FH12 footprints 0.20 mm apart; a `Ground` track 0.20 mm from an FH12 land; a non-FH12 pad pair at 0.20 mm. Each is first shown to be reported without the new rule, and is still reported with it. A test that is not reported without the rule is a faulty test, not a result |
| Parity and courtyards | schematic parity 0 and 0 courtyard overlaps, as stage 3 |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` empty apart from the stored generator source-hash line allowed by DS-286; `regen-all.sh --check` passes |
| Boards | board files of the stage 3 copies byte-equal to 51527c93; only rule files differ |
| Reproducibility | the DS-287 term: files byte-identical; native DRC by parity items, courtyard items, per-type and unconnected counts; a capped type is a floor |
| Exit | any STOP or failed row exits non-zero |
| Breakdown | the stage 1 tables for K, JL, JR and JR's 14 items, each item with a kind |
| Status | `git status` shows changes only under `scripts/stack/studies/fh12_land_clearance/`, `scripts/stack/studies/link_recheck/` and, in stage 2, `scripts/stack/studies/fh12_variant/` |

Output: `scripts/stack/studies/fh12_land_clearance/` with `breakdown.json`, `result.json` and a README whose
headings state the results.

## STOPs

Return to the design authority with figures.

- No retained rigid multilayer fabricator record, or one that does not cover this stack. The flex-board page does not count. This STOP is expected today; it comes after stage 1 and goes to the owner.
- A recorded minimum spacing above 0.20 mm.
- The oracle measures a land gap under 0.20 mm. Do not lower the rule value.
- The rule cannot be scoped to one footprint, by expression or by per-reference rules.
- The rule changes the count of any other DRC type, or a negative test that is reported without the rule is no longer reported with it.
- A tracked rule file or generator output would have to change.
- A JL or JR `clearance` item, or a JR `items_not_allowed` item, that is new and does not involve an FH12 pad or
  void copper.
- Any change to a board file, to the lock, or to `link-gate.json`.
- A missing oracle.
- A stage 3 copy or DRC report that differs from `boards.sha256`.

## NOT RUN, to be listed in the result

- A track-to-land or zone-to-land rule for FH12 escapes. Stage 1 gives the figures; the design authority rules
  with the routing briefs.
- Rip-up of void copper on P, EL, O1, O3 and O5.
- Routing and zone refill.
- A fabricator's review of the board, and any quote or order.
- Solder bridging between lands in assembly; the mask web is a figure only.
- Physical fit of the FH12 on its lands.
