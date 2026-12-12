# EL joint parts task (DS-14, DS-28, DS-285), Revision 7

Status: Revision 7 after the DS-301 fixes (DS-302); then one independent review. Earlier: Revision 6 after the two STOPs (DS-301); fixes run, then one independent review. Earlier: Revision 5 after the checkpoint (DS-300); Revision 4 after the design authority's reading of stage 0 (DS-297). Stage 1 may run, the `fh12v-lib`
rebuild first. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an
unvalidated draft.

## Principle

The EL-to-P joint is six 2x4 sites, 48 contacts: 18 signal, 12 AGND, 18 rail. The FH12 variant draws it with 12
placeholder symbols that have no footprint. This task gives the two real parts their evidence, symbols and
footprints, corrects the socket code in the land-pattern record, and puts the real parts into the variant. With
the switch off, every tracked board output stays byte-identical.

| Half | Part | Board, face |
| --- | --- | --- |
| Socket | `CLT-104-02-L-D-BE-K-TR` (DS-28, bottom entry) | EL, B.Cu |
| Stacker | `TW-04-02-L-D-170-SM-P-TR` (DS-14, as `land-patterns.json` names it) | P tab, F.Cu |

## Start

- This task runs in its own worktree on its own branch, seeded from the durable stage 3 copy
  (`/mnt/project-files/osc-fh12-variant/stage3/`), each file equal to `boards.sha256`. It shares no cache
  with the link re-check or the land clearance work.
- The durable seed holds no `fh12v-lib`, which every copied `sym-lib-table` names. Before any ERC or parity run
  on the seed, rebuild the variant tree with `variant.py` in this worktree, to a seed output root. Its counts
  must equal `result-ds285.json` (62 links, 124 FH12 parts, 6 joint sites, 12 placeholders, 26 pass-throughs,
  0 ERC errors). A difference is a STOP.
- `bash scripts/checks/regen-all.sh` in that worktree, with any tracked regeneration committed before task edits.
- `pnpm circuit:check` before and after, and before and after stage 1. `--online` is never used.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit. It is the diff base for the switch-off term.
- The review of the link re-check and land clearance results has landed (0822bc3b); the DS-292 gate for stage 3
  and stage 4 is met.
- `git add` by path only. Aggregate outputs that conflict at merge are regenerated, not hand-merged.
- A cache export with a time stamp (`master.net`) is hashed raw and with its date line removed; the second hash
  is the one compared.

## No outward action

Read retained files in this repository and in circuit-dev-resources only. No supplier contact, quote, order or
web form. A source that is needed and not retained is a STOP for the owner.

## Stage 0, inventory, no edits

Report all of this, then go on to stage 1. Stage 3 waits for the design authority's reading.

1. **Sources.** For each file in `samtec/clt/` and `samtec/tw-sm/` of circuit-dev-resources: path, SHA-256 against
   the README inventory, revision, and what it covers.
   Say for each option of each code whether the print and the recommended layout cover it: CLT position count 04,
   lead style `-02`, plating `-L`, `-D`, `-BE`, no `-A`, `-K`, `-TR`; TW position count 04, lead style `-02`, `-L`,
   `-D`, `-170`, `-SM`, `-P`, no `-A` or `-LC`, `-TR`. Coverage rule: a figure covers the code when the options it
   does not show leave the land unchanged. Features of an option not ordered are left out of the footprint: the
   two `-A` alignment holes on both parts.
2. **Identity.** Decode both part codes from the prints. Report any supplier line. A missing supplier line is
   reported as UNRESOLVED and is not a STOP.
3. **Land-pattern record.** `design/stack/connectors/land-patterns.json` is hand-kept and no file hashes it.
   Confirm that, and list the fields of entry `clt-d-2x4` that still describe the top-entry code. Confirm that
   `design/stack/geometry/land-pattern.json`, `parameters.json` and `stack-candidate.json` already use the
   bottom-entry figures (envelope 6.42 x 8.70 mm; relief hole 0.91 = 0.86 + 0.05 mm).
4. **Sites.** From `stack-candidate.json`, the six `EL-P-E1..E6` sites: centres, envelopes, relief holes
   (0.91 mm there, 0.86 mm in DS-28; report the difference and its source), pin maps.
5. **Boards.** The P candidate outline lacks the three tabs of `stack-candidate.json` `candidate.tabs`
   (brief review, open item 1). Report the three rectangles, the gap from each to O1, O3, O5 and EL in plan, and
   DS-40's "four tabs" against the three recorded. On the EL copy, list every part inside each socket envelope,
   parts without a courtyard included.
6. **Heights.** Socket and stacker body heights and the pin length from the prints, against the 7.2 mm gap and the
   1.6 mm EL board.
7. **Placeholders.** The 12 placeholder references, their pin maps, and the joint-view export that exists only
   because placeholders are excluded from the board.

## Stage 1, evidence, its own commit

Follow `.claude/skills/component-spec-audit/references/new-component-workflow.md` and `circuit/WORKFLOW.md`.

- Two owner bundles, one per exact part code, with sources cited by vendor URL, stored path and SHA-256.
- Facts: pin numbering, pitch, row spacing, body size and height, land pattern, hole for bottom entry, pin
  length and post height, current rating per contact if printed. A fact not on a retained page is UNSOURCED and
  says so.
- Both parts stay unpublished: `selected` in `circuit/publication/selection.json` does not rise.
- Files allowed to change: the two bundle directories; `inventory.json` and `direct-routing.json` under
  `.claude/skills/component-spec-audit/references/` (two lines, two cases); `circuit/generated/preflight.json`;
  `circuit/publication/selection.json`; `doc/src/content/docs/components/index.mdx`. List them in the result.

## Stage 2, library and the record

- Symbols and footprints from a generator beside `scripts/libgen/gen_fh12_connectors.py`, following the FH12
  precedent (4d5fe9c6). Existing symbol and footprint blocks stay byte-equal; the aggregate
  `symbols/zudo-osc-hole-field.kicad_sym` gains only the two new symbols.
- Courtyards of both new footprints by `courtyard_growth_mm` of `land-patterns.json`, the rule the envelopes in
  `stack-candidate.json` were derived with. Report each courtyard against its recorded envelope.
- Socket footprint from the bottom-entry figure of the retained layout: the eight 0.86 +0.05/-0 mm NPTH
  pass-through holes, without the `-A` holes. Stacker footprint from the double-row figure, without the `-A` or
  `-LC` holes.
- Pad numbers follow each print's own pin numbering.
- Edit `design/stack/connectors/land-patterns.json` only, in entry `clt-d-2x4`: `part_working_code` to
  `CLT-104-02-L-D-BE-K-TR`; `pegs_holes.pass_through_relief_holes` status and `superseded_reason`;
  `pass_through.status`. Record the file's SHA-256 before and after. Nothing is regenerated from it. A byte change in
  `design/stack/geometry/land-pattern.json`, `parameters.json` or `stack-candidate.json` is a STOP.

## Stage 3, the variant

- The 12 placeholders become six socket parts on EL and six stacker parts on P, with footprints, on the board.
- **Anchor.** `relief_holes[n].center` with `pin_map[n-1]` in `stack-candidate.json` is the reference: the net
  at hole n is `pin_map[n-1]`. Each part's own pin at that hole comes from its print and the mated position
  (EL B.Cu facing P F.Cu at one site centre). Write it as a table per site: hole, socket pin, stacker pin, net.
  Status: DERIVED from SOURCED prints with an ASSUMED mating orientation, until the coupon.
- The verifier checks the joint by that table.
- The variant tree is written to a new output root, given as an argument. `.circuit-cache/fh12v-*`, `fh12v-lib`
  and `fh12-variant/run` of the stage 3 run are not overwritten.
- The joint-view export and its placeholder checks are removed. EL rails still enter through the 18 rail contacts.
- The switch stays the explicit `--variant` argument.

## Stage 4, boards, on new copies

Copies of the stage 3 EL and P candidates in a new cache directory with their own hash list.

- **Tabbed P copy.** The P copy's outline becomes the union of its present outline and the five rectangles of
  `candidate.tabs`: `TAB-EL`, `TAB-CONTROL-O2`, `TAB-CONTROL-O4`, `TAB-POWER` and `TAB-POWER-AGND`. Outline only;
  the power-post lands are not placed. The result is one closed Edge.Cuts loop, no other item changed.
  The tracked P board is not edited. The SUB toggle task uses this copy.
- Six sockets on EL B.Cu and six stackers on P F.Cu, each at its site centre and axis from `stack-candidate.json`.
- No existing part moves. The lock stays byte-equal.
- **Independent pad check**, written apart from the table generator and importing none of it: at each of the 48
  hole centres, the socket pad and the stacker pad of that column and row side carry `pin_map[n-1]`.
- On the EL copy, `UNSELECTED-BULK-2:F.Cu` and `UNSELECTED-BULK-3:F.Cu` are cut to x ≤ 214.5 mm (DS-31, panel
  frame; the same edge reads x ≤ 314.5 mm in the board frame of the stage 4 report), with areas recorded before
  and after. The tracked EL board is not edited.

## Acceptance

| Row | Term |
| --- | --- |
| Evidence | `pnpm circuit:check` passes; every fact has a source or says UNSOURCED; `selected` unchanged; only the listed stage 1 files changed |
| Record | `clt-d-2x4` names the `-BE-` code; `land-pattern.json`, `parameters.json` and `stack-candidate.json` byte-equal |
| Library | existing symbol and footprint blocks byte-equal; footprint pads and holes equal the retained figures, dimension by dimension, in a table; no `-A` hole; each courtyard equals its recorded envelope within 0.01 mm, or the difference is listed with its cause |
| Counts | 62 links, 124 FH12 parts, 6 joint sites, 12 joint parts with footprints, 0 placeholders, 0 GH headers |
| Nets | the verifier passes against the master netlist; 48 contacts: 18 signal, 12 AGND, 18 rail; 26 pass-throughs; the retired list unchanged |
| Numbering | the per-site table; the independent pad check passes at 48 of 48 holes; mutations each fail: two contacts swapped on one side, the table mirrored along the row, the two rows swapped |
| ERC | 0 errors on all 8 boards; no warning that the stage 2 record of the FH12 task does not have |
| Outline | the P copy outline equals the old outline plus the five tab rectangles; one closed loop; no other item differs from the stage 3 P copy |
| Boards | parity 0 on EL and P with the joint parts included; 0 courtyard overlaps; every stacker courtyard inside the tabbed outline; 0 existing parts moved; unique UUIDs; `items_not_allowed` 0 on EL after the DS-31 cut |
| Heights | body heights and pin length against 7.2 mm, as figures |
| Switch off | No tracked board, schematic or generator output changes. `git diff <start> -- boards schematic design symbols footprints` shows only: the new symbol sources and footprints, and 3D models under `footprints/kicad/zudo-osc-hole-field.3dshapes/`; the two new symbols in `symbols/zudo-osc-hole-field.kicad_sym`; `design/stack/connectors/land-patterns.json`; `design/connectors/samtec-el-joint.json`; the two unpublished-record entries in `design/standard/catalogue-publication.json`; and stored hash lines that follow an allowed file, in `design/reports/instrument-readiness.json`, `design/power/monitor-permit-native-report.json` and `design/power/monitor-reference-capacitance-report.json`. Every changed line is listed in the result |
| Reproducibility | the DS-287 term |
| Exit | any STOP or failed row exits non-zero |

## STOPs

Return to the design authority with figures.

- An option of either part code that no retained figure covers under the coverage rule.
- A retained document that contradicts DS-14 or DS-28: the pin does not pass the bottom-entry socket, the mated
  height does not fit 7.2 mm, or the hole differs from the relief holes by more than the record explains.
- A byte change in `land-pattern.json`, `parameters.json` or `stack-candidate.json`.
- A socket or stacker courtyard overlaps a part, a hole or the board edge.
- A stacker courtyard outside the tabbed P outline, or a tab rectangle that meets a part of another board in
  the same plane.
- A jack, pot or toggle would have to move; any lock byte change.
- An ERC error; a net difference; a rail contact without a path.
- A tracked board output changes with the switch off beyond the listed files.
- The stage 3 variant tree of the earlier run would be overwritten.

## NOT RUN, to be listed in the result

- Top entry of the stacker pin through the bottom-entry socket on a coupon (DS-28).
- Physical mating, numbering and mated height on parts.
- Rail current per contact and voltage drop on the EL-to-P path.
- Routing on EL and P; rip-up of the void copper on both.
- The platen relief under the 48 tips (DS-28) and the assembly procedure.
- Orderability of either part.
- Removal of the `-K` film and the `-P` pad before mating.
- The tab outline in P's tracked source and in the board generator: an adoption item.
- The plan gaps of the tabs to O1, O3 and O5 (0.15 mm and 2.1 mm, different planes) as physical edge clearances.
- The power-post lands on `TAB-POWER` and `TAB-POWER-AGND`.
- The socket pad to its own NPTH (0.130 mm nominal on Samtec's layout, 0.2 mm NPTH to track in the retained fabricator
  capture, 0.25 mm board minimum): ruled after the review, from the tail-foot position on the print. The 28 items
  stay unrelaxed.
- The DS-31 reserve cut in EL's tracked source: an adoption item.

## Revision log

- Revision 1 (SHA-256 `9ef5e834ce3d7fe8acb57ff262dbb2a347f4d9283a61c8eb702a3f77abf054cb`): first brief, DS-292.
- Revision 2: applies the design authority's text changes of DS-293 after the brief review at c65a589c, findings C1 to C9.
- Revision 3: applies the design authority's text changes of DS-295 after the focused recheck at 25e46d6e.
- Revision 4: applies the wording changes of DS-297 after the stage 0 report (wt-b 74a799db): five tabs, the four `land-patterns.json` fields and its hash, two NOT RUN items.
- Revision 5: applies DS-300 at the checkpoint (wt-b 14448bfa): the Switch off row names the allowed hash lines and records.
- Revision 6: applies DS-301 after the STOP at wt-b 740f6f94: EL reserve cut to DS-31, Boards row, two NOT RUN items.
- Revision 7: applies DS-302: the pad-to-NPTH NOT RUN line.
