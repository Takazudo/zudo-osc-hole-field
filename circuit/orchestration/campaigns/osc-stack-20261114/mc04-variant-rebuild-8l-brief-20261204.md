# FH12 variant copies of JR, JL and K converted to eight layers (DS-325), Revision 2

Status: Revision 2, bounded task, no brief review. Runs in the second worktree (wt-b) on the head that holds
the eight-layer definitions. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is
an unvalidated draft.

## Purpose

The final FH12 variant copies of JR, JL and K are six-layer boards. The board definitions now say eight
layers. This task converts those three copies and proves that only the layer table and the planes changed.
The variant chain is not rerun. No placement, net, rule or part changes. Nothing is routed.

The tracked boards of JR, JL and K are not inputs: they carry the older J9-link placement and are not the
routing base. The README says so.

## Inputs, pinned

| Input | Pin |
| --- | --- |
| Final six-layer copies | `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/`: `mnta-osc-jack-right` (board `f739e8ac…`), `mnta-osc-jack-left` (`0e33056e…`), `mnta-osc-core` (`68e34bd5…`), with their rule, project and schematic files, by `mount-agnd-boards.sha256` |
| Board definitions | `design/boards/osc-jack-right.json`, `osc-jack-left.json`, `osc-core.json` at the start commit: eight layers, read only |
| Transform | `scripts/stack/studies/jr_pilot4/` 8L transform (`s8_make.py` and what it imports), copied into the output folder with the board by argument |
| Scratch reference | JR pilot 4's 8L starting copy in `/mnt/project-files/osc-fh12-variant/jr-pilot4/`, by its hash list |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |

References are seeded into `.circuit-cache/v8-ref-<board>/`, checked and never written. Converted copies are
built under `.circuit-cache/v8-<board>/`. Output: `scripts/stack/studies/variant_rebuild_8l/`. Durable copy:
`/mnt/project-files/osc-fh12-variant/eight-layer/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`.
- `git add` by path only, under the output folder. No force push, no amend.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder.
- No script reads another worktree's cache by path. No package is installed.
- The durable six-layer folders are not changed, moved or deleted.

## Conversion

For each of the three copies:

- Add In5.Cu and In6.Cu so the copper layers are F.Cu, In1.Cu to In6.Cu, B.Cu, with the roles of the board
  definition.
- **JR and JL.** The +12V plane area moves from In4.Cu to In5.Cu. The −12V fill on In3.Cu is removed. A −12V
  plane is added on In4.Cu on the outline the +12V plane uses. Zone names follow the form the generators use
  (`pcbgen:<board>:pour:<name>:<layer>`), so a later prepare step recognises them. Every other zone stays.
- **K.** The copy carries no zones and gets none: layer table only. Its planes enter at the prepare step from
  the eight-layer definition, as before.
- Nothing else is written: no footprint, pad, net, track, via, rule file, project file, keep-out or rule area.
  A rule area keeps its layer list; the neck-down areas stay on their four layers.

The transform was written for JR's prepared board. Each change needed to run it on the bare `mnta-` copies and
on JL and K is listed in the README with its reason.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every pin equal before and after; lock byte-equal; from the start commit, `git status` shows changes only under the output folder; the durable six-layer folders unchanged by hash |
| Placement | per board, 0 footprints differ from the six-layer reference in reference, position, rotation or face |
| Nets and pads | per board, every pad and its net identical to the reference; the FH12 contact nets equal the allocation; the mounting pads on AGND as in the reference |
| Copper | tracks and vias identical to the reference (0 on each, or the reference's count) |
| Rules and areas | `.kicad_dru` and `.kicad_pro` byte-equal to the reference; keep-outs and rule areas identical item for item |
| Layers | eight copper layers in the order of DS-318, matching the board definition |
| Zones | JR and JL: AGND on In1.Cu, −12V plane on In4.Cu, +12V on In5.Cu, no −12V zone on In3.Cu; every other zone identical to the reference, with the count stated. K: 0 zones, as its reference |
| Only-layers difference | a text diff of each converted board against its reference, classed: layer table, the named zone changes, or other. "Other" must be empty |
| Planes | JR and JL after a refill: AGND, −12V and +12V one area each, or each island listed with bounds and cause |
| Against the scratch copy | JR: layer table and the three plane zones equal those of pilot 4's 8L starting copy; other differences (the preparation's trimmed keep-outs and removed neck-down areas) listed with their cause |
| DRC and parity | per board: parity 0; courtyard items, per-type and unconnected counts equal to the reference's report, or each difference listed with its cause in the planes; a capped type is a floor |
| Links | `scripts/stack/geometry/check.py` and the link re-check pass on the converted copies as on the references |
| K prepare check | on a scratch copy only: the prepare step adds K's planes from the eight-layer definition on In1.Cu, In4.Cu and In5.Cu, one area each after a refill; the converted K copy itself stays without zones |
| Reproducibility | a second conversion is byte-identical (DS-287 terms for DRC) |
| Supersession | `eight-layer/SUPERSEDES.md` and the README list the six-layer copies of JR, JL and K that are superseded for routing, by folder and hash line; the old folders untouched |
| Exit | non-zero on a STOP or a failed row |
| Durable copy | the three converted copies with rule, project and schematic files, reports and `eight-layer-boards.sha256` under `/mnt/project-files/osc-fh12-variant/eight-layer/` |

Output: `stage0.json` (kept from Revision 1), `convert.json`, `compare.json`, `result.json`, the hash list and
a README whose headings state the results. The README names the three copies that later briefs must pin and
states that the tracked boards are not the routing base.

## STOPs

Return to the design authority with figures.

- A pinned input differs from its hash line.
- The transform cannot be applied to a copy without writing something outside the layer table and the named
  zones. Say what.
- The "other" class of the diff is not empty.
- Parity is not 0; `check.py` or the link re-check fails where the reference passed.
- A plane on JR or JL is not one area and the cause is not a keep-out or hole of the reference.
- The prepare step cannot add K's planes from the definition on a scratch copy.
- Any lock byte change; a tracked file outside the output folder changes; the oracle is missing.

Not a STOP: neck-down areas naming four layers (listed); a DRC count that differs with a stated cause in the
planes.

## NOT RUN, to be listed in the result

- A rerun of the variant chain; the chain's stage 3 sources are cache candidates and are not rebuilt here.
- Conversion of the intermediate six-layer copies (stage 3, rule copies, SUB stage 3).
- P, EL and O1 to O5: not eight-layer boards, not touched.
- Routing; placement relief; neck-down source lists and In6.Cu neck-down areas.
- The dielectric stackup, fabricator review and cost; no quote is requested.
- Electrical checks, physical fit and any first article.

## Revision log

- Revision 1: rebuild of the chain from the tracked boards (DS-323). Stopped at stage 0: the chain starts from
  cache candidates and the tracked boards hold an older placement.
- Revision 2 (DS-325): the three final copies are converted by the pilot 4 transform; K gets its layer table
  only; acceptance is identity with the six-layer references outside layers and planes.

Manager note (DS-325 (5)): the four stage 3 source candidates were preserved on 2026-12-05 at `/mnt/project-files/osc-fh12-variant/stage3-sources/` with `SHA256SUMS` (board hashes match the pins; two K PNG renders omitted because the mount did not keep their bytes).
