# JR pilot 2 brief review: ADMIT AFTER FIXES (6 blocking, 8 non-blocking)

2026-12-01. Focused review of the new terms of `mc04-jr-pilot2-routing-brief-20261201.md`, Revision 1 (DS-306,
`f80c65e2`):
- the pre-fan class (stage 2b);
- branches A and B, with their caps, the attempt-2 condition, result-board selection and the Method and
  Reproducibility rows;
- the changed FH12, rail and M2 terms.

Carried-over terms are not reviewed again. Read-only, except this file. Evidence:
- the pilot 1 study at `cf0a3ed1` (`scripts/stack/studies/jr_pilot/`);
- `scripts/pcbgen/route.py`;
- the durable mount-AGND hash list;
- pilot 1's Freerouting log in `.circuit-cache/jr-pilot-a2/`;
- DS-287, DS-299 and DS-306.

NOT RUN: KiCad, DRC, Freerouting and every study script, because a brief review executes nothing. Every board here
is an unvalidated draft.

## Stage 0 item 2 holds: `route.sh --no-fanout` is tracked, and `route.py` imports the session itself

- `route.py` has `--no-fanout`, which `router()` turns into Freerouting's `--router.fanout.enabled=false`.
  `route.sh` passes it through. The STOP does not fire.
- A session file is imported only inside `route.py`. When Freerouting exits 0 and `output.ses` exists, `route.py`
  runs `route_kicad.py finish … --ses …` through the oracle.
- On a time-out (`TIMEOUT DRAFT`, exit 3), `route.py` kills the container and imports nothing.
- To import a session kept from an earlier run, pilot 1 used `s3_attempt.sh post`, which runs prepare and then
  finish. Its `run` mode passes no `--no-fanout`, and its paths are hard-coded to pilot 1 (finding 1).

## 1 BLOCKING: the base is ambiguous, and pilot 1's scripts refuse pilot 2's paths

**Location:** the Base table, the copy paths, stage 1 ("run unchanged"), stage 2, and stage 3 branch A.

**Defects:**
- **The base is ambiguous.** The durable `mount-agnd/` holds four JR copies:
  - `mnta-osc-jack-right`: the AGND board, `f739e8ac…`;
  - `mntb-`: the unchanged base, `482024a5…`;
  - `mntra-` and `mntrb-`: refilled scratch copies.

  "The JR copy of the mount-AGND task" does not say which one.
- **The netlist has no source in reach.** No JR netlist is in the durable hash list or the records. The mount-AGND
  run's netlist is in another worktree's cache, which the brief forbids reading by path.
- **Pilot 1's scripts refuse pilot 2's paths:**
  - `s1_run.sh`, `s1_prep_edit.py`, `s1_drop_neckdown.py`, `s2_run.sh`, `s2_apply.sh`, `s2_drc.sh` and `s3_attempt.sh`
    refuse any path not under `.circuit-cache/jr-pilot-*`, so `.circuit-cache/jr-p2-*` is refused.
  - `s1_run.sh` and `s1_record.py` read `.circuit-cache/fh12s3r-osc-jack-right`, the board with unconnected mounting
    pads, not the mount-AGND base.
  - `s2_route.py` reads `.circuit-cache/jr-pilot-s0/out/metrics.json`.
  - `s3_attempt.sh` takes its stage 2 board from `jr-pilot-prep`.
  - The changed stage 2 terms need changed scripts in any case.

**Required fix:** "The base is `mount-agnd/boards/mnta-osc-jack-right/`, pinned by its line in
`mount-agnd-boards.sha256` (board `f739e8ac…`; `.kicad_pro` and `.kicad_dru` equal to the rule copy's). It is
seeded into `.circuit-cache/jr-pilot2-base/` and checked against that list.

The netlist is exported from that copy's schematic through the oracle and hashed raw and with its date line
removed. Parity is KiCad's DRC against the copy's schematic.

Pilot 1's scripts are copied into `scripts/stack/studies/jr_pilot2/`, with the base, work paths and path guard
taken as arguments (prefix `.circuit-cache/jr-pilot2-`). A diff against `cf0a3ed1` is recorded, and every change
beyond paths and the three changed terms is listed."

## 2 BLOCKING: the pre-fan set and the stub are not measurable as written

**Location:** stage 0 item 4, stage 2b and the Pre-fan row.

**Defects:**
- **The set is counted on the wrong board.** Stage 0 counts it on the base, which has no copper, but stage 2b
  applies it after stage 2 has routed thousands of items.
- **"Open connection" is undefined.** AGND pads on F.Cu and B.Cu with a full zone connection are joined by the fill
  after refill.
- **"Short stub" has no length.**
- **The via size is unstated.**
- **The order is unstated**, though the result depends on it.
- **"Rails … go to their plane" has no target for +5V**, which has no plane.

**Required fix:** "The pre-fan set is computed on the stage 2 board after refill: every SMD pad that is an end of a
complete-native-ratsnest edge and touches no track or via.
- Pins are processed by reference, then pad number.
- The stub is on the pad's face at class width, at most 1.0 mm (ASSUMED) from the pad edge to the via centre.
- The via is the class via: Default 0.6/0.3, Rails and Ground 0.7/0.3.
- +12V and −12V pins go by via to In4 and to the In3 fill, and AGND pins to In1. A +5V pin gets a stub-end via
  like a signal pin.
- The record gives the set size, vias placed, and pins not placed with the reason."

## 3 BLOCKING: branch B's wall-clock cap contradicts its byte-identical reproducibility, and its order is undefined

**Location:** stage 3 branch B and the Reproducibility row.

**Defects:**
- **The cap breaks reproducibility.** A 14,400 s wall-clock cap stops at a load-dependent point, so a second run
  cannot be held byte-identical. "If branch B's second run would exceed the cap" cannot be known in advance.
- **The order is undefined.** "Block by block" names no block set or order. Nets that belong to no block have no
  place.
- **Behaviour at the cap is undefined.** The brief does not say what is applied when the cap falls inside a class.
- **Per-class checks are missing.** No DRC or critical-copper check is stated per class, though stage 2 has them.

**Required fix:**
- "Blocks are the board definition's `regions` instances in file order; nets in no region come last. Within a
  block, connections go shortest first, ties by net name.
- The branch records a completed-connection index. At the cap, the connections completed so far are applied by
  `grid_apply.py`, the rest are open, and the index is recorded.
- The second run replays to the same index and must be byte-identical up to it. A cap reached at a different
  index on the second run is reported.
- After each class: DRC 0 parity and 0 error-severity items, and every stage 2 and 2b item unchanged."

## 4 BLOCKING: branch A will likely yield no session, and the attempt-2 test cannot tell a fanout pass from a routing pass

**Location:** stage 3 branch A (attempts, attempt-2 condition), result-board selection, and the Branch A and
Reproducibility rows.

**Defects:**
- **A time-out leaves no session.** Freerouting writes the `-do` session only when the job ends. On a time-out
  `route.py` keeps none; pilot 1's a1 and a2 had none. The brief sets no `--max-passes`; the default 20 applies, so
  a run that is still passing at 7,200 s yields nothing, and branch A's board is the common base.
- **The attempt-2 test cannot be read reliably.** Pilot 1's log reader (`s3_attempt.sh`, `[Pp]ass … (\d+)`)
  counted "Fanout pass #1" as a pass: a2 reads "Passes 1" with no routing pass reached.
- **The branch A board is undefined.** With two attempts, "branch A's board" is not named.

**Required fix:**
- "Attempt 1 uses `--no-fanout --max-passes 2` (ASSUMED), so Freerouting can end and write its session within
  7,200 s.
- Attempt 2 runs only if attempt 1 timed out and its log has at least one line matching `Auto-router pass #<n>`
  (not `Fanout`). It uses `--max-passes 4` and 14,400 s.
- The pass count read from the log counts routing-pass lines only.
- Branch A's board is the attempt with a session that has the fewest open connections, then the fewest vias. With
  no session it is the common base, and branch A is reported as routing nothing.
- Pilot 2's run step passes `--no-fanout`. Replay from a kept session is prepare and then `route_kicad.py finish`,
  as in `s3_attempt.sh post`."

## 5 BLOCKING: the M2 term leaves near pads on the opposite face, the via-pair count and two known failures undefined

**Location:** the stage 2 changed term "Inverting nodes (M2)", the Critical nets stage 2 row and the M2 STOP.

**Defects:**
- **Near pads on the opposite face are excluded.** "Within 5.0 mm … on their own face, with no via" rules out a
  pad within 5.0 mm on the face opposite the pin. Stage 0 of pilot 1 found 40 node pads opposite their amplifier.
- **The via-pair allowance is ambiguous.** "One via pair" can be read per node or per far pad. U8418's nodes have
  up to three pads 9 to 36 mm away.
- **The distance is undefined.** No basis is given for the measurement.
- **Two failures are left with no outcome.** U4147.13 (pads about 4 mm away) and U8417.9 (4.9 mm) failed under the
  one-face term in pilot 1. They fall under the unchanged ≤ 5.0 mm rule. The STOP covers only a node that fails "even
  with one via pair", so they have neither a fallback nor a STOP.

**Required fix:**
- "Distance is plan distance from pad centre to the inverting-input pin centre.
- A pad within 5.0 mm on the pin's face joins with no via. A pad within 5.0 mm on the opposite face takes one via.
- Each pad beyond 5.0 mm may use one via pair, with its inner track on In2.Cu or In3.Cu. Length and vias are
  reported per pad.
- A node that cannot complete under these terms goes to the STOP with its distances, whatever the distance."

## 6 BLOCKING: the Method row, which decides the method for the other boards, cannot be computed as written

**Location:** the Method row and the README's closing section.

**Defects:**
- **The time basis is unnamed.** It could be wall time, router time, or time including heavy-guard queueing.
- **"Completed connection" has no count rule.** Branch A with no session has zero, so the figure divides by zero.
- **"K's pin and connection counts" has no record.**
- **The scaling form is unstated.**

**Required fix:**
- "Time is the branch's own run time: `router_runtime_sec` per attempt, or branch B's process time. Queue waits
  are excluded and reported apart.
- Completed connections are the common-base open edges minus the branch's open edges, both from the complete native
  ratsnest. With zero completed, the figure is reported as not defined.
- K's counts are the SMD pins and native open edges of the K stage 3 rule copy (`fh12s3r-osc-core`), counted by
  the same script.
- The estimate scales linearly by open edges and is marked ASSUMED."

## N1 non-blocking: a 0.6 mm via does not fit a 0.5 mm lane side by side

**Location:** the FH12 escapes term. A Default via (0.6 mm) plus 0.20 mm clearance needs a 0.8 mm pitch.

**Fix:** say that adjacent lanes' vias are staggered along the escape axis. Add the count of link stub-end vias (118
expected) to the Critical nets stage 2 row.

## N2 non-blocking: the "Against pilot 1" row expects equal copper where the terms changed

**Location:** stage 2 intro and the Against pilot 1 row. Classes 1 (FH12 term) and 3 (rail and TP terms) are changed
on purpose, and the base fills differ with the mounting pads on AGND.

**Fix:** expect equality for classes 2 and 5 only. List differences in classes 1 and 3 by the changed term.

## N3 non-blocking: finishing will almost certainly be dropped, and branch B gets none

**Location:** branch A finishing and result-board selection. `finish_routes.py` removes dangling items on nets with
no pour and counts via links on F.Cu and B.Cu only. Unrouted pre-fan and stage 2 stubs will be removed, which fails
the critical-copper check.

**Fix:** state that this outcome is expected. Either skip finishing, or apply the same rule to both branches so the
comparison is even.

## N4 non-blocking: the image keep-out count differs from pilot 1's

**Location:** the branch A DSN check. Pilot 1 found 6 image keep-out entries for the 4 NPTH holes.

**Fix:** "image keep-outs only from the four NPTH mounting-hole footprints (6 entries in pilot 1)".

## N5 non-blocking: via in pad at the load-wire terminals carries an open process term

**Location:** the rails term. TP990013, TP990015 and TP990017 are `LoadWireTerminal_4x4mm` on B.Cu. The board
definition's `load_terminal_transfer` requires a factory-qualified filled or capped via-in-pad, or a documented
wire-solder process (#38, NOT RUN #65).

**Fix:** cite it, and add it to the NOT RUN list.

## N6 non-blocking: the DS-299 neck-down trigger is not measured

**Location:** stage 0 item 3 and NOT RUN. DS-299 rules the DSN-filter wrapper if open connections are "mainly at IC
pin rows".

**Fix:** stage 0 item 3 also counts pilot 1's open connections with an end within 2 mm of an IC pad row. The README
states whether the DS-299 trigger is met.

## N7 non-blocking: joining a −12V island is unspecified

**Location:** the M2 term ("an island that holds a −12V pad is joined").

**Fix:** "joined to the main In3 fill by a Rails-class track or a via pair, recorded with the island's bounds".

## N8 non-blocking: the Requests row lacks a source per item

**Fix:** name the record each request comes from: `critical.json` for stacked pairs and M2 distances, and
`prefan.json` for unfanned pins.

## New terms keep the project rules

- No part moves; placement issues become requests.
- The lock is read only.
- KiCad runs only through `scripts/kicad/run.sh`.
- The router image is digest-pinned and offline.
- Threads are min(4, half the host CPU count), as DS-299 rules.
- There are no outward actions.
- Nothing is called validated.
