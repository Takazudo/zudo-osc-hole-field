# FH12 variant chain of JR, JL and K rebuilt on eight layers (DS-321, DS-323)

Status: Revision 1, bounded task, no brief review. Runs in the second worktree (wt-b) after the eight-layer
definitions (DS-318 to DS-322) are merged into the first worktree and wt-b is brought to that head. Limits
ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Purpose

Every FH12 variant candidate of JR, JL and K in durable storage was built from six-layer boards. The tracked
boards are now eight-layer. This task runs the same variant chain again on the eight-layer boards and proves
that nothing but the layer table and the planes differs. It changes no placement, no net, no rule and no
script behaviour. It routes nothing.

## Inputs, pinned

| Input | Pin |
| --- | --- |
| Start | the first worktree's head after the DS-322 merge, recorded by commit; tracked boards of JR, JL and K on eight layers |
| Variant source and chain scripts | `scripts/stack/studies/fh12_variant/` (`run_variant.sh`, `run_s3.sh`, `variant.py`, `place_s3.py`, `rules_s3.py`, `s3_check.py`), `scripts/stack/studies/sub_toggle_variant/` (`run_sub_s3.sh`), `scripts/stack/studies/fh12_mount_agnd/` (`run_mount.sh`), at that commit |
| Allocation | `link-net-allocation-candidate.json`, SHA-256 `8c1bee03…` |
| Lock | `design/grid/placements.lock.json`, SHA-256 `297300b0…8dbe8` |
| Master netlist | `/mnt/project-files/osc-fh12-variant/master.net`, hashed raw and with its date line removed (`1eddb7ba…7b0240`) |
| Six-layer references | `stage3/boards.sha256` (175 entries); `stage3-rules/fh12s3r-boards.sha256` (178 entries); the SUB stage 3 tree (`sub_toggle_variant/stage3-tree.sha256`); `mount-agnd/mount-agnd-boards.sha256` with `mnta-osc-jack-right` `f739e8ac…`, `mnta-osc-jack-left` `0e33056e…`, `mnta-osc-core` `68e34bd5…` |
| Scratch reference | JR pilot 4's 8L starting copy in `/mnt/project-files/osc-fh12-variant/jr-pilot4/`, by its hash list |

Six-layer references are seeded into `.circuit-cache/v8-ref-<name>/`, checked against their hash lines and
never written. New copies are built under `.circuit-cache/v8-<step>-<board>/`. Output:
`scripts/stack/studies/variant_rebuild_8l/`. Durable copy: `/mnt/project-files/osc-fh12-variant/eight-layer/`.

## Start

- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`.
- `git add` by path only, under `scripts/stack/studies/variant_rebuild_8l/`. No force push, no amend.
- Do not edit `design/`, `boards/`, the variant source, any generator or another study folder. The chain
  scripts are run as they are; a wrapper that only passes paths and hash lists lives in the output folder.
- No script reads another worktree's cache by path. No package is installed.
- The durable six-layer folders are not changed, moved or deleted.

## Stage 0, no edits

1. Name the chain per board, with the exact commands and their order as last run: stage 3 placement and FH12
   parts; rule copies with land rules 1 and 2; for K the SUB core stage 3; mounting pads on AGND. Say which
   steps also write copies of P, EL and O1 to O5.
2. Confirm the tracked boards of JR, JL and K are eight-layer and equal the hashes recorded by the
   definitions task.
3. Confirm the variant switch is off by default: with the switch off, a run changes no tracked file.
4. List anything in the chain scripts that names a layer or a six-layer table. A script that would need a
   change to run on eight layers is a STOP, not an edit.
5. Say where plane and fill specifications enter each variant copy, and whether the six-layer `mnta-` copies
   carry zones.

## Stage 1, rebuild

Run the chain of stage 0 on the eight-layer tracked boards, in order, for JR, JL and K. Copies of P, EL and
O1 to O5 that the same steps write are kept only for comparison.

## Stage 2, compare each new copy with its six-layer reference

For JR, JL and K, at each step of the chain, item by item:

- footprints: reference, position, rotation, face, pads, pad nets, pad-to-net assignment of every FH12 contact
  and mounting pad;
- tracks and vias (0 expected on the final copies, as before);
- rule files and project files;
- keep-outs, neck-down areas, no-signal areas and other rule areas;
- the layer table, zones and their layers.

Then native DRC with schematic parity and refill on each final copy, compared with the reference's report by
the DS-287 terms.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | every pin equal before and after; lock byte-equal; from the start commit, `git status` shows changes only under the study folder; the durable six-layer folders unchanged by hash |
| Switch off | with the variant switch off, no tracked board, schematic or generator output changes |
| Placement | per board and step, 0 footprints differ from the six-layer reference in reference, position, rotation or face |
| Nets | per board and step, pad nets identical to the reference; the 14 JR mounting pads and all others on AGND as in the `mnta-` references; FH12 contact nets equal to the allocation |
| Rules | `.kicad_dru` and `.kicad_pro` byte-equal to the reference at the same step; land rules 1 and 2 present |
| Layers | eight copper layers in the order of DS-318; AGND, −12V and +12V specified on In1.Cu, In4.Cu and In5.Cu wherever the reference carried the corresponding area; no −12V fill on In3.Cu |
| Only-layers difference | every difference between a new copy and its reference is in the layer table, zones or layer lists of areas; each other difference is listed with its cause |
| Against the scratch copy | JR's final copy against pilot 4's 8L starting copy: layer table and planes equal; differences (neck-down areas among them) listed with cause |
| DRC and parity | per final copy: parity 0; courtyard items, per-type and unconnected counts equal to the reference, or each difference listed with its cause; a capped type is a floor |
| Other boards | copies of P, EL and O1 to O5 written by the same steps equal their six-layer hash lines; a digest-only difference is listed |
| Links | FH12 positions and pairings unchanged, so the link re-check (DS-295) and `scripts/stack/geometry/check.py` pass on the new copies as on the references |
| Reproducibility | a second run of stages 1 and 2 is byte-identical (DS-287 terms for DRC) |
| Supersession | a list of the six-layer durable copies of JR, JL and K that the new copies supersede, by folder and hash line, written to the study README and to `eight-layer/SUPERSEDES.md`; the old folders untouched |
| Exit | non-zero on a STOP or a failed row |
| Durable copy | the new copies at every step for JR, JL and K with rule and project files, reports and a hash list `eight-layer-boards.sha256` under `/mnt/project-files/osc-fh12-variant/eight-layer/` |

Output: `scripts/stack/studies/variant_rebuild_8l/` with `stage0.json`, `compare.json`, `result.json`, the hash
list and a README whose headings state the results. The README names the new JR, JL and K copies that later
briefs must pin, and states that the six-layer copies are stale but kept.

## STOPs

Return to the design authority with figures.

- A tracked board of JR, JL or K is not eight-layer or differs from the definitions task's hash.
- A chain script needs a change to run on eight layers. Say which line and why.
- A footprint, pad net, rule file or area differs from the reference outside the layer table, zones and layer
  lists.
- A copy of P, EL or O1 to O5 differs from its hash line in content.
- With the switch off, a tracked file changes.
- Parity is not 0 on a final copy; the link re-check or `check.py` fails where the reference passed.
- A pinned input differs; any lock byte changes; a tracked file outside the study folder changes; the oracle
  is missing.

Not a STOP: a neck-down area that names four layers only (listed; DS-320 sends the lists to the routing work);
a DRC count that differs with a stated cause in the planes.

## NOT RUN, to be listed in the result

- Routing of any board; the JR pilots are not re-run here.
- Placement relief, part shifts and any placement change.
- Neck-down source lists and In6.Cu neck-down areas.
- The EL joint parts, the P tabbed copy and the CLT pad trim copies: P and EL are not eight-layer boards and
  are not rebuilt.
- The dielectric stackup, fabricator review and cost; no quote is requested.
- Electrical checks, physical fit and any first article.

## Revision log

- Revision 1: first brief, DS-321 step 3, confirmed by DS-323.
