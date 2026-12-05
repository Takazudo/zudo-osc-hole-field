# Zone identities on the converted JR and JL copies, and the plane step's other callers (DS-328)

Status: bounded task in wt-b, on dc485298. Every board stays an unvalidated draft; #318 stays HOLD; nothing is
adopted; no outward action. Standing terms apply: KiCad 10.0.6 through `scripts/kicad/run.sh` only,
`pnpm circuit:check` before and after, `git add` by path, no force push, no amend, lock byte-equal, no
footprint moved. The first worktree is running the JR block relief study and is not touched.

## Step 1, re-identify the plane zones

Inputs: `v8-osc-jack-right` (`10239aee…`) and `v8-osc-jack-left` (`07675863…`) from
`/mnt/project-files/osc-fh12-variant/eight-layer/boards/`, by `eight-layer-boards.sha256`.

- For each board, set the UUID of the −12V plane zone on In4.Cu and of the +12V plane zone on In5.Cu to the
  value the generator gives (`stable_uuid(board,'pour','-12V_plane:In4.Cu')` and the +12V counterpart), and
  update every reference to the old UUIDs inside the file. AGND already matches.
- Nothing else is written. K has no zones and is not touched.
- Write the results as a new revision: `v8r2-osc-jack-right` and `v8r2-osc-jack-left`, with their rule,
  project and schematic files copied unchanged, and a hash list `eight-layer-r2-boards.sha256` in the same
  durable folder. The `v8-` copies stay, and `SUPERSEDES.md` gains the two lines.
- Correct the transform copy in the study folder so a new conversion gives these identities directly, and
  show that converting the `mnta-` references with it yields the `v8r2` boards byte for byte.
- Provide the re-identification as a small script that takes a board by argument, so the manager can apply it
  to JR pilot 7's input board.

## Step 2, the plane step's other callers

List every caller of the changed function and module. Class each:

- A: covered by the clean-tree regeneration, output byte-identical. Name the output.
- B: not in the regeneration; rerun now; output byte-identical. Name the output and its hash.
- C: a routing or long stage; NOT RUN, with the reason and why the changed code cannot alter its result.

A caller with a tracked output may not be in class C.

## Acceptance

| Row | Term |
| --- | --- |
| Diff | each `v8r2` board differs from its `v8-` board only in the two zone UUIDs and their references; the diff is in the record with a line count |
| Identities | the three plane zones on each board carry the generator's UUIDs |
| Plane step | on scratch copies of the `v8r2` boards the fixed step runs without refusing, changes 0 footprint lines and leaves AGND, −12V and +12V one area each after a refill |
| DRC and parity | per board, equal to the `v8-` report by the DS-287 terms; parity 0 |
| Transform | converting the `mnta-` references with the corrected transform reproduces the `v8r2` boards byte for byte |
| Callers | every caller classed A, B or C with its evidence |
| Checks | stack tests with 0 failures; `pnpm circuit:check`; the durable `v8-` copies and six-layer folders unchanged by hash |

Record: in `scripts/stack/studies/variant_rebuild_8l/`, restate the reproducibility row as "boards and records
byte-identical; `reports/drc.json` equal by the DS-287 terms; render images differ with equal board hashes",
and add the `v8r2` pins to the README's list of copies that later briefs must pin.

## STOPs

- A `v8r2` diff holds anything beyond the two UUIDs and their references.
- The fixed step still refuses on a `v8r2` scratch copy, or changes a footprint line.
- A caller with a tracked output changes by a byte, or cannot be rerun.
- A durable `v8-` or six-layer copy changes; any lock byte changes; the oracle is missing.

## NOT RUN, to be listed

- Routing; placement relief; neck-down areas on In6.Cu.
- The merge into the first worktree: the manager's, after the review and after the relief study's run ends.
