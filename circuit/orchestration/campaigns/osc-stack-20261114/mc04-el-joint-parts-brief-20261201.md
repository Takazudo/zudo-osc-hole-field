# EL joint parts task (DS-14, DS-28, DS-285), Revision 1

Status: Revision 1, for independent brief review. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic
and PCB here is an unvalidated draft.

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

- `bash scripts/checks/regen-all.sh`, with any tracked regeneration committed before task edits. One task at a
  time runs it.
- `pnpm circuit:check` before and after. The component validator in strict mode before and after stage 1.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Record the start commit. It is the diff base for the switch-off term.
- Do not run `run_s3.sh`. Do not write to `.circuit-cache/fh12s3-*` or `.circuit-cache/fh12s3r-*`.

## No outward action

Read retained files in this repository and in circuit-dev-resources only. No supplier contact, quote, order or
web form. A source that is needed and not retained is a STOP for the owner.

## Stage 0, inventory, no edits

Report all of this, then go on to stage 1. Stage 3 waits for the design authority's reading.

1. **Sources.** For each file in `samtec/clt/` and `samtec/tw-sm/` of circuit-dev-resources: path, SHA-256 against
   the README inventory, revision, and what it covers. Say for each part code whether the print and the recommended
   layout cover that exact option: `-BE-` bottom entry with its hole, `-K-`, `-TR`; `-D-`, `-170-`, `-SM-`, `-P-`.
2. **Identity.** Decode both part codes from the prints. Report any supplier line. A missing supplier line is
   reported as UNRESOLVED and is not a STOP.
3. **Land-pattern record.** Name the producer of `design/stack/connectors/land-patterns.json`, or say that it is
   hand-kept. Name every reader (`scripts/stack/geometry/check.py`, `scripts/checks/mc02_access_contract/audit.py`,
   others) and every output that depends on entry `clt-d-2x4`.
4. **Sites.** From `stack-candidate.json`, the six `EL-P-E1..E6` sites: centres, envelopes, relief holes
   (0.91 mm there, 0.86 mm in DS-28; report the difference and its source), pin maps.
5. **Boards.** Does the P candidate outline contain the six stacker envelopes (the tab to about y 167.4)? Does the
   EL copy have each socket envelope free once its GH header is gone? List every part inside each envelope.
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
- Files allowed to change: the two bundle directories, `inventory.json`, `circuit/generated/preflight.json`,
  `circuit/publication/selection.json`, `doc/src/content/docs/components/index.mdx`. List them in the result.

## Stage 2, library and the record

- Symbols and footprints from a generator beside `scripts/libgen/gen_fh12_connectors.py`. New files only; no
  existing symbol or footprint changes.
- Socket footprint from the bottom-entry figure of the retained layout, with its holes. Stacker footprint from the
  double-row figure. Courtyards by the project's rule in `land-patterns.json` (`courtyard_growth_mm`).
- Pad numbers follow each print's own pin numbering.
- Correct entry `clt-d-2x4` to `CLT-104-02-L-D-BE-K-TR` with the bottom-entry copper pattern, through its producer
  if it has one. Regenerate what depends on it. Report every tracked file that changes and why.

## Stage 3, the variant

- The 12 placeholders become six socket parts on EL and six stacker parts on P, with footprints, on the board.
- **Physical numbering.** Derive, from the two prints and the mated position (EL B.Cu facing P F.Cu at one site
  centre), which stacker pin meets which socket pin. Write it as a table per site. Status: DERIVED from SOURCED
  prints with an ASSUMED mating orientation, until the coupon.
- Nets: each site's eight nets from `stack-candidate.json` `pin_map`, the same net on both mated pins.
- The verifier checks the joint by the physical table, not pin n to pin n, unless the table says they are equal.
- The joint-view export and its placeholder checks are removed. EL rails still enter through the 18 rail contacts.
- The switch stays the explicit `--variant` argument.

## Stage 4, boards, on new copies

Copies of the stage 3 EL and P candidates in a new cache directory with their own hash list.

- Six sockets on EL B.Cu and six stackers on P F.Cu, each at its site centre and axis from `stack-candidate.json`.
- No existing part moves. The lock stays byte-equal.
- If stage 0 item 5 shows the P outline does not contain the stacker envelopes, place EL only and return the P
  figures to the design authority.

## Acceptance

| Row | Term |
| --- | --- |
| Evidence | two bundles pass the strict validator; every fact has a source or says UNSOURCED; `selected` unchanged |
| Record | `clt-d-2x4` names the `-BE-` code; stack geometry checks pass; changed tracked files listed |
| Library | new files only; footprint pads and holes equal the retained layout figures, dimension by dimension, in a table |
| Counts | 62 links, 124 FH12 parts, 6 joint sites, 12 joint parts with footprints, 0 placeholders, 0 GH headers |
| Nets | the verifier passes against the master netlist; 48 contacts: 18 signal, 12 AGND, 18 rail; 26 pass-throughs; the retired list unchanged |
| Numbering | the per-site table; a mutation swapping two contacts on one side fails |
| ERC | 0 errors on all 8 boards; no warning that the stage 2 record of the FH12 task does not have |
| Boards | parity 0 on EL and P with the joint parts included; 0 courtyard overlaps; 0 existing parts moved; unique UUIDs |
| Heights | body heights and pin length against 7.2 mm, as figures |
| Switch off | `git diff <start> -- boards schematic design symbols footprints` shows only the new library files, the land-pattern correction and its listed dependants, and the stored generator source-hash line allowed by DS-286 |
| Reproducibility | the DS-287 term |
| Exit | any STOP or failed row exits non-zero |

## STOPs

Return to the design authority with figures.

- A print or layout that does not cover the exact option of either part code.
- A retained document that contradicts DS-14 or DS-28: the pin does not pass the bottom-entry socket, the mated
  height does not fit 7.2 mm, or the hole differs from the relief holes by more than the record explains.
- The land-pattern correction changes site geometry, an envelope or a clearance in `stack-candidate.json`.
- A socket or stacker courtyard overlaps a part, a hole or the board edge.
- The P outline does not contain a stacker envelope (stage 4 for P only).
- A jack, pot or toggle would have to move; any lock byte change.
- An ERC error; a net difference; a rail contact without a path.
- A tracked board output changes with the switch off beyond the listed files.

## NOT RUN, to be listed in the result

- Top entry of the stacker pin through the bottom-entry socket on a coupon (DS-28).
- Physical mating, numbering and mated height on parts.
- Rail current per contact and voltage drop on the EL-to-P path.
- Routing on EL and P; rip-up of the void copper on both.
- The platen relief under the 48 tips (DS-28) and the assembly procedure.
- Orderability of either part.
