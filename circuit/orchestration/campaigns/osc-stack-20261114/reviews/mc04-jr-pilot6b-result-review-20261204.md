# JR pilot 6b result review (DS-321): ACCEPT WITH RECORD FIXES

Reviewer: independent result review, read-only apart from this file.

Reviewed:
- result `scripts/stack/studies/jr_pilot6b/` at 78e0ee05;
- brief `mc04-jr-pilot6b-swap-rerun-brief-20261204.md`, Revision 1;
- durable copy `/mnt/project-files/osc-fh12-variant/jr-pilot6b/`.

The board stays an unvalidated draft on a scratch eight-layer copy. Nothing here is order-ready.

## Verdict: ACCEPT WITH RECORD FIXES; the 293 → 282 result holds and nothing blocks

Every gate holds when checked independently:

- the queue;
- closure of each kept swap;
- copper;
- DRC;
- replay;
- the durable copy;
- the interruption record.

The fixes are wording. They concern what "79 not reached" means, and where the 278 dangling vias come from.

## Queue equals pilot 6's refilled after-class-9 list, edge for edge

- **Queue against pilot 6.** The 293 queued edges match pilot 6's `open-edges-after-9.json` as a multiset of
  (net, length, sort).
- **Record check.** `queue_check` in `swap/stage2/rec-s-swap.json` matches on both ends as well: `only_here` and
  `only_in_pilot6` are empty, and the clusters' board hash 685ee0ad… is the pilot 6 durable board after class 9.
- **No plane-joined edges.** The candidate pilot 6 used, the complete native ratsnest after an in-memory refill,
  already counts the planes as joined. So the 9 AGND and 6 Rails (+5V) edges left in the queue are genuinely open.
- **Order.** Inverting-node edges come first (2), then "no channel" (116), then "no via site" (177), as brief
  lines 41–43 require.

## Each kept swap closes exactly one refilled edge, and every lifted connection is complete

The pilot 6 after-class-9 list was compared with `open-edges-final.json` by (net, length, both ends).

- **Exactly the kept edges closed.** 12 edges disappear. 11 of them are exactly the 11 kept swaps' edges.
- **The twelfth is a moved endpoint, not a closure.**
  - It is the XA722A4EC7F452FB17AC1 edge from U7403.16 (6.9429 mm).
  - It reappears as the single "new" edge, U7403.16 to the same net's rerouted track (7.3335 mm).
  - That net is the one lifted in swap 1 (class 9 #148). Its existing open edge only moved its track end.
- **Lifted nets are whole again.** Every lifted net has the same number of open edges as before (10 swaps with 1
  rejoin, plus queue entry 145 with 2 rejoins), so each lifted connection was completed.
- **Count.** 293 − 11 = 282, matching the final DRC `unconnected_items` of 282.

## Copper changes only in the lifted copper and the new copper

Block comparison of the pilot 6 board after class 9 (685ee0ad…) with the final board (1f45802b…):

- **Unchanged blocks.** Footprints and zones are byte-identical.
- **No edits in place.** No segment or via keeps its UUID with changed bytes.
- **Removed copper.**
  - 380 segments and 12 vias, 392 items, equal to `removed_items`.
  - The removed set is exactly the union of the `copper_uuids` of the 11 lifted connections, from pilot 6's
    `rec-7-link.json` and `rec-9-rest.json`.
  - All of it is on the lifted nets, all of which are Default-class (no Rails or Ground pattern).
- **Added copper.** 840 segments and 44 vias, only on the edge nets and the lifted nets.
- **Consequences.**
  - Classes 1 to 6 and 8, and every unlifted class 7/9 item, are unchanged.
  - Lifted copper is only Default class 7/9: 571 connections are liftable (122 class 7, 449 class 9); 11 were
    lifted (5 class 7, 6 class 9), each once.

## DRC: 0 errors, 0 parity; warning types identical to the board after class 9

- **Final stage 3 DRC.** 0 rule errors, 0 parity, 0 FH12 items, 282 unconnected.
- **Per-type warnings.** Identical to the pilot 6 after-class-9 DRC: copper_sliver 1, silk_edge_clearance 5,
  silk_over_copper 199, silk_overlap 199, text_height 59, via_dangling 199.
- **No new type.** Unlike pilot 6's swap, no `track_dangling` appears.
- **The three types at 199 are floors.**
  - via_dangling: uncapped it is 278.
  - silk_over_copper and silk_overlap: footprint artwork on unchanged footprints, already at the cap before the pass.

## The 278 dangling vias all existed on the board after class 9; none comes from a swap

- **Added vias cannot dangle.** Each of the 44 added vias is the endpoint of at least 2 tracks of its own net, so
  none is dangling.
- **The 278 are pre-existing.** Every dangling via on the final board is therefore one of the 3,184 vias it shares
  with the board after class 9.
- **The drop from 290 to 278 is not from removed vias.** None of the 12 removed (lifted) vias was a one-track via.
  The drop is consistent with new edge or rejoin copper ending on existing stub vias.
- **No effect on the result.** The dangling vias are warnings from the class 6 fan-out stubs, and no acceptance row
  counts them. Pilot 6 recorded 290 on the same starting board.

## Script changes stay within the brief

- **s2b_swap.py.** Its changes beyond paths are exactly the brief's terms:
  - the refilled queue, with the STOP on inequality (exit 3);
  - the "no channel" before "no via site" order;
  - 8 candidates;
  - per-edge outcomes;
  - the not-reached list;
  - MAX_EDGES with the entry-50 checkpoint.
- **Project-file path.** The script now reads the work folder's project file rather than pilot 6's cache path, as
  the start rule "no script reads another worktree's cache" requires.
- **s2b_run.sh.** Adds the oracle-side refilled clusters before and after, and the closure check (exit 4).
- **s3_run.sh.** Takes the pose base by argument.
- **New scripts.** `s6b_*` are study-local.
- **Untouched.** `scripts/pcbgen/` is unchanged. Commit 78e0ee05 touches only `scripts/stack/studies/jr_pilot6b/`.
  The other campaign files changed since 71cbaa31 belong to the manager and this reviewer.
- **Lock.** Byte-equal.

## Replay sound: the first 50 queue entries reproduce byte for byte

- **Proposal.** The replay's `prop-s-swap.json` and the record run's `prop-s-swap-at-50.json` both hash 37363fa2….
- **Trials.** The replay made 373 trials, the same as the record run's trials on queue indices 0–49.
- **Records.** The replay's 50 edge records equal the record run's pass-1 records for those indices.
- **Coverage.** The range holds 7 of the 11 kept swaps, so it tests real swaps.
- **Why it is valid.** The checkpoint is written before entry 50 is processed, and the replay stops at the same
  position.

## Durable copy and interruption record are honest

- **Durable copy.** `sha256sum -c SHA256SUMS` passes 48 of 48, and the list equals `durable-files.sha256`. It holds
  the final board, the swap record, the logs and the reports, as brief line 77 requires.
- **Attempts.** The logs show the 4 attempts as stated: the dev check, the record run, the replay and stage 3, each
  with `verdict=PASS`, `END rc 0` and the reported seconds. There was no interruption and no reused output.
- **NOT RUN list.** It matches brief lines 90–93.

## Findings

1. **NOT BLOCKING: "79 edges unreached" reads as 79 queue edges never tried; all 293 were tried in pass 1.**
   - Location: README.md "3920 trials…" and "What the swap pass can and cannot close"; `rec-s-swap.json`
     `safety_stop_queue_position` [2, 202].
   - Pass 1 covered all 293 edges. The stop came in pass 2 at position 202 of the 282 still-open edges, so the 79
     are pass-2 retries.
   - The outcome table covers pass 1 only, while the bullets mix both passes (381 + 103 + 11 + 1 + 79 = 575 =
     293 + 282).
   - Fix:
     - state "every queued edge was tried once in pass 1; 79 of the 282 pass-2 retries were not reached";
     - label the table "pass 1".
2. **NOT BLOCKING: the dangling-via line gives no origin.**
   - Location: README.md "DRC" section.
   - Fix: add that the 278 all exist on the board after class 9 (290 there), and that no added via dangles.
3. **NOT BLOCKING: the completion comparison should name the one moved edge.**
   - Location: README.md "Refilled open edges went from 293 to 282".
   - Fix: list the XA722A4EC7F452FB17AC1 edge whose track end moved (6.9429 → 7.3335 mm) after its connection was
     lifted and rerouted, so that a reader matching the two lists finds 12 removed and 1 added.
4. **NOT BLOCKING: the plane-join test in `queue_check` is close to a tautology.**
   - Location: s2b_swap.py, the `plane_joined` test.
   - On the refilled basis, two clusters that both hold a via on a one-area plane are already one cluster, so 0 is
     guaranteed. The real proof is the queue's equality with pilot 6's refilled list.
   - Fix: say so in the Queue row.

## NOT RUN by this review

- **Native DRC and refill rerun:** wt-b stage 4 may hold the heavy-guard slot. The durable DRC summaries and the
  board hashes were used instead.
- **Second swap run:** not run.
- **Electrical and fabrication checks:** not run.
