# MC-04 JR hand-routing work list, desk task (DS-337)

Revision 1, 2026-12-05. Design authority DS-03. Bounded executor brief.

## Purpose

Prepare a starting list for option 0 of the DS-336 owner card ("Route the rest by hand"): the open connections of
JR sorted so that a person can see where the work is, of what kind it is and in what order to take it. The owner
has not chosen yet. This list changes nothing and starts no hand routing.

## Status and limits

- Every board is an unvalidated draft. Nothing is adopted. #318 stays HOLD.
- Desk task: read existing records only. No KiCad oracle, no docker, no router, no heavy run. Short pure-Python
  reads of JSON records are allowed.
- If a field is not in an existing record, write "NOT AVAILABLE" with the record that lacks it. Do not run the
  oracle to get it.
- No board, definition, placement or generated page changes. The lock is not touched.
- Run `pnpm circuit:check` before the first edit and after the last.
- Take no outward actions. No push without the manager's word. English only.

## Where

| Item | Value |
| --- | --- |
| Worktree | `/home/user/wt-a` at or after `dd4b94bf` |
| Folder (new) | `scripts/stack/studies/jr_hand_worklist/` |
| Input 1 | `scripts/stack/studies/jr_pilot6b/open-edges-final.json`, `result.json`, `swaps.json`, `copper-use.json` (282 open edges; sort 175 / 107) |
| Input 2 | branch B's final open-edge and unsited-pin records in `scripts/stack/studies/jr_pilot7/` (275 open edges; sort 173 / 102; 146 unsited pins) |
| Input 3 | large records under `/mnt/project-files/osc-fh12-variant/jr-pilot6b/` and `jr-pilot7/`, read only |
| Input 4 | regions and neck-down areas under `design/partition/`; blocks and instances as used by `jr_block_relief/demand.py` |

Record each input's path and SHA-256.

## Base of the list

- The list's base is pilot 6b's 282 edges on pilot 6b's final board. That board has standard vias only.
- Branch B's 7 closures used the 0.45/0.20 mm via, which is not adopted (DS-336). Mark those 7 edges
  "closed in pilot 7 branch B with the small via only". They stay on the list.
- Give branch B's 275 as a second column, so both counts can be read per group.

## Fields per open edge

| Field | Content |
| --- | --- |
| Edge | net, the two ends (reference and pin, or via or track end), face of each end |
| Net class | Default, Rails or Ground |
| Block | circuit family and instance (envelope, offset, mix4_vca, wavefolder, noise, or other) |
| Region | placement region of each end; "crosses regions" when they differ |
| Kind | "no via site" or "no channel", from the pilot's sort, with the recorded reason |
| Unsited pin | whether an end is an unsited pin, and its recorded blocker (via keep-out, pad or clearance) |
| Distance | straight-line distance between the ends, in mm |
| Neck-down | whether an end lies in a neck-down area |
| Cluster | the pilot 6b cluster it belongs to, when recorded (`s6b_clusters.py` output) |
| Link net | whether the net goes to an FH12 link contact |
| Branch B | still open, or closed with the small via only |

## Tables for the README

1. Open edges by block and instance, with both counts (282 and 275), split by kind.
2. Open edges by region, with both counts, split by kind; the ten densest regions named.
3. Open edges by net class and by link net or local net.
4. Unsited pins by part type and by blocker reason.
5. Distance bands: up to 2 mm, 2 to 5 mm, 5 to 15 mm, over 15 mm.
6. Edges that share a net: nets with 1, 2, 3 or more open edges (pilot 6b: 226 open nets).

## Suggested order of work

- Give one ordered list of work packages, each a region or a cluster, densest first, with its edge count and
  kinds.
- For each package add one hint line on what a person would likely have to do, drawn only from recorded
  reasons: for example move an existing track aside, use a via in a pad, change layer under a part, or nudge a
  part. Mark every hint ASSUMED. Do not estimate hours.
- List separately the edges on Rails and Ground, and the edges on link nets, since an error there affects more
  than one circuit.

## Outputs

- `worklist.json`: one row per edge with the fields above, in a stable order (net, then ends).
- `worklist.csv`: the same rows, for a spreadsheet.
- `README.md`: verdict headings, the six tables, the ordered packages, the inputs with hashes, a NOT RUN list.
- A script that rebuilds the three files from the inputs, and a second run of it showing byte-identical output.

## STOP conditions

- An input record is missing or its edge count is not 282 or 275. Report the count found.
- The edge sets disagree in a way not explained by branch B's 7 closures and its new copper. List the edges.
- A needed field would require the oracle for more than a few edges. Stop and report which field.

## Acceptance table for the README

| Row | Condition |
| --- | --- |
| Inputs | paths and hashes recorded; counts 282 and 275 confirmed |
| Coverage | every edge has block, region and kind, or "NOT AVAILABLE" with the reason |
| Sums | each table sums to 282 and to 275 |
| Rebuild | second run byte-identical |
| No runs | no oracle, router or heavy run was used |
| `pnpm circuit:check` | before and after, with exit codes |

## NOT RUN by design

- Any routing, placement change or oracle read.
- JL and K lists. JL's list waits for the JL fan-out check; K has no routing result.
- Time or effort estimates.

## Revision log

| Rev | Date | Change |
| --- | --- | --- |
| 1 | 2026-12-05 | First issue (DS-337) |
