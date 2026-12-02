# Eight-layer board definitions for JR, JL and K (DS-316, DS-318)

Status: Revision 1, no brief review, one checkpoint after stage 0. Runs in the second worktree (wt-b), after it
is fast-forwarded to the first worktree's head. This is a specification change by owner decision (DS-316). It
adopts no variant and no routed board; #318 stays HOLD. Every schematic and PCB stays an unvalidated draft.
Nothing is ordered or quoted, and no supplier is contacted.

## What changes

The board definitions of JR (`osc-jack-right`), JL (`osc-jack-left`) and K (`osc-core`) go from six copper
layers to eight. −12V gets a plane of its own instead of a fill on a signal layer.

| Layer | Now | After |
| --- | --- | --- |
| F.Cu | signals, local AGND fill | unchanged |
| In1.Cu | continuous AGND | unchanged |
| In2.Cu | inner signals | unchanged |
| In3.Cu | inner signals with −12V plane fill | inner signals; no −12V fill |
| In4.Cu | continuous +12V plane | continuous −12V plane |
| In5.Cu | none | continuous +12V plane |
| In6.Cu | none | inner signals |
| B.Cu | signals, local AGND fill | unchanged |

Fixed terms:
- `layers` 8; `thickness_mm` stays 1.6; copper 2 oz on every layer.
- Dielectric thicknesses are not modelled. The record says "not modelled; no fabricator 8-layer stackup is
  retained". No impedance, creepage or via aspect figure is derived from the stackup.
- Net classes, rule files, outlines, mounting holes, keep-outs on existing layers, regions, domains,
  `placement_uids`, netlists and schematics do not change.
- `design/grid/placements.lock.json` stays byte-equal (SHA-256 `297300b0…8dbe8`). No footprint moves, rotates
  or flips on any board.

## Boards that do not change

P (`osc-control`, four layers), EL (`osc-stage-optical`, two layers, 0.4 mm), O1 to O5, the panel and the
fixtures keep their definitions. Their tracked outputs must regenerate byte-equal. If one of them cannot,
because a shared generator or record names a layer of JR, JL or K, that is reported at stage 0 and not edited
without a ruling.

## Start

- wt-b is fast-forwarded to the first worktree's head; the commit is recorded. The first worktree is running
  JR pilot 6 and is not touched; no script reads its cache by path.
- `bash scripts/checks/regen-all.sh`; any tracked regeneration is committed first, and the start commit is
  recorded after it. No other task in this worktree runs it at the same time.
- `pnpm circuit:check` before and after.
- KiCad 10.0.6 through `scripts/kicad/run.sh` only. A missing oracle is a failure, not a skip.
- Heavy runs go through `$HOME/.claude/scripts/heavy-guard.sh`.
- Specifications and generators are edited; generated outputs are regenerated, never hand-edited. Conflicts in
  aggregate outputs are regenerated, not merged by hand.
- `git add` by path only. No force push, no amend. Sibling repositories are read only. No package is installed.
- Study files go under `scripts/stack/studies/eight_layer_definitions/`.

## Stage 0, no edits, then a checkpoint

The report answers each item with file paths and line references.

1. **HOLD scope.** What #318 holds, from the epic and the decision log. If it forbids changing a board
   definition, STOP.
2. **Readers of the layer count.** Every generator, check, test and record that reads `layers` or `stackup` of
   a board definition, or names In3.Cu, In4.Cu or a six-layer table directly. For each: does it follow the
   definition, or hard-code six layers or a layer role; which boards it serves; what it writes.
3. **Tracked outputs.** Every tracked file expected to change when the three definitions change, by
   generator, and every tracked file that must not change.
4. **Plane and fill sources.** Where the AGND, +12V and −12V areas of JR, JL and K are specified (the `routing`
   key, a pour generator, `route_kicad.py prepare`), and at which step they enter a board file.
5. **K and −12V.** How K delivers −12V today: the specified area, whether the tracked K board holds it, and
   why the mount-AGND K copy shows no −12V fill. Whether K's −12V loads and feed points sit so that a plane on
   In4.Cu serves them.
6. **Copper on changing layers.** For the tracked boards of JR, JL and K: tracks, vias and zones per layer.
   Any track on In3.Cu or In4.Cu, and anything that would sit on a layer whose role changes.
7. **Layer-bound geometry.** Keep-outs, neck-down areas, no-signal areas, foil collar and ground records that
   name an inner layer of these boards (`design/partition/` receipts and proposals among them).
8. **Through parts.** Whether any footprint or pad on these boards lists explicit inner layers instead of all
   copper layers.
9. **Stale candidates.** The durable variant copies of JR, JL and K under
   `/mnt/project-files/osc-fh12-variant/`, by folder and hash list, that are six-layer boards.
10. **Scratch comparison.** The layer table and plane areas of JR pilot 4's 8L starting copy, from its durable
    record, as the reference for stage 2.
11. **Stackup evidence.** What the retained fabricator capture says for eight layers at 1.6 mm and 2 oz, quoted
    with path and SHA-256; absent rows stated as absent.

Stage 0 ends with the list of files stage 1 would edit and the list of outputs stage 2 would regenerate.
**Editing starts only on the design authority's word.**

## Stage 1, specification and generators

- The three board definitions take the table above: `layers`, the eight `stackup` rows, the plane and fill
  specifications moved to their new layers, and the In3.Cu −12V fill removed.
- Each generator or check that hard-codes six layers or a layer role for these boards is changed to follow the
  definition. A reader that serves other boards too must give them byte-equal output.
- Tests that assert the six-layer table are updated to the definition, not deleted. A test is not weakened.
- Records that name a moved layer (item 7) are regenerated by their generator. A record with no generator is
  listed and left; it is not hand-edited.

## Stage 2, regeneration and checks

- `bash scripts/checks/regen-all.sh`, then the board generation for JR, JL and K by their tracked entry points.
- Native DRC with schematic parity on each regenerated board of JR, JL and K, compared with the same report
  before the change.

## Acceptance

| Row | Term |
| --- | --- |
| Inputs | lock byte-equal; sibling repositories unchanged; the first worktree untouched |
| Definitions | the three definitions carry the table above and `layers` 8; thickness 1.6; the stackup note "not modelled"; no other key changed, shown by diff |
| Placement | 0 footprints moved, rotated or flipped on JR, JL and K, by reference and position against the boards before |
| Layer table | each regenerated board has eight copper layers in the stated order; AGND, −12V and +12V planes are specified on In1.Cu, In4.Cu and In5.Cu; no −12V fill on In3.Cu |
| Against the scratch copy | JR's layer table and plane layers equal those of pilot 4's 8L starting copy; each difference listed with its cause |
| Unchanged boards | every tracked output of P, EL, O1 to O5, the panel and the fixtures byte-equal to before |
| Tracked changes | only the files listed at the checkpoint; each changed file named with its generator; no generated file edited by hand |
| DRC and parity | per board: parity items equal to before; no new error-severity item by type against the report before, or each one listed with its cause |
| Tests and checks | `pnpm circuit:check` passes before and after; the tests of every changed script pass; each test changed is listed with the reason |
| Stale candidates | the durable six-layer variant copies of JR, JL and K listed by folder; none rebuilt, none deleted |
| Reproducibility | a second regeneration from a clean tree gives byte-identical tracked outputs |
| Exit | non-zero on a STOP or a failed row |

Output: `scripts/stack/studies/eight_layer_definitions/` with `stage0-report.md`, `stage0.json`, `result.json`
and a README whose headings state the results.

## STOPs

Return to the design authority with figures.

- #318's HOLD covers board definitions.
- A tracked board of JR, JL or K holds tracks or vias on In3.Cu or In4.Cu, or other copper that the new layer
  roles would strand. List it; do not move or delete it.
- A reader hard-codes six layers in a way that cannot follow the definition without changing another board's
  output.
- A keep-out, area or record bound to an inner layer has no generator, and leaving it unchanged would make a
  board wrong.
- A footprint lists explicit inner layers that the new stack does not cover.
- A tracked output of P, EL, O1 to O5, the panel or a fixture changes.
- A footprint moves; any lock byte changes; parity changes; a test would have to be weakened to pass.
- K's −12V cannot be served by a plane on In4.Cu as specified. Say what is in the way.
- The oracle is missing.

Not a STOP: no fabricator stackup is retained for eight layers (recorded as not modelled); the variant
candidates are stale (listed).

## NOT RUN, to be listed in the result

- The dielectric stackup, board thickness tolerance and via aspect ratio at eight layers and 2 oz; the
  fabricator's review; cost. No quote is requested.
- Any electrical check: plane impedance, return paths with the new reference layers, current in the planes.
- Rebuilding the FH12 variant chain (stage 3 copies, rule copies, mount-AGND, joint parts) on eight layers.
- Routing of JR, JL or K; the JR pilots stay on their scratch copy until the variant chain is rebuilt.
- Physical fit, link and joint geometry beyond the unchanged 1.6 mm thickness, and any first article.
- Any change to P, EL, O1 to O5 or the panel.

## Revision log

- Revision 1: first brief, DS-318, carrying out DS-316.
