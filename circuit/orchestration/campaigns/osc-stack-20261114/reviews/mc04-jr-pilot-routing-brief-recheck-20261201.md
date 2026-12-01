# JR pilot routing brief recheck: stage 1 may start; stage 3 is blocked by 2 findings

2026-12-01. Focused recheck of `mc04-jr-pilot-routing-brief-20261201.md`, Revision 2 (DS-298, `b5879613`, SHA-256
`824ff18f…fa54300`), against the review at `a9fc6131` and the stage 0 record at `c5e30435`
(`scripts/stack/studies/jr_pilot/stage0-report.md`, `stage0.json`, probe outputs in `.circuit-cache/jr-pilot-s0/out/`).
Scope: B1 to B5; N1 to N9 checked by diff only; the two new stage 0 findings. Read-only, except this file. I read
the exported DSNs and `route.py` myself. NOT RUN: KiCad, DRC, Freerouting and every routing step, because a recheck
executes nothing. Every board named here is an unvalidated draft.

Stage 1 does not depend on either blocking item and may start. Stage 3 may not start until R1 and R2 are fixed in
the brief.

## B1 resolved: the router is given a board with 0 parity and 0 error-severity items

Mounting pads now take AGND in stage 3 step 6, after finishing (stage 1 step 6, the Prepared board row, and the
final Parity row). Stage 0 item 10 ran `route.py`'s own sequence on the trimmed copy with the two rule areas. It
found 0 parity items and 0 error-severity items, with the same 464 warnings in every variant, so
`route.py` lines 329 to 331 would not refuse. Stage 2 copper is gated on the same condition.

## B2 resolved: the DSN carries a full-outline wire keep-out on In1.Cu and on In4.Cu

In `out/a/input.dsn`, two `wire_keepout` entries (lines 633 and 635) cover the outline `[277.5, 70, 414, 214]` on
In1.Cu and on In4.Cu. Vias stay allowed. The baseline export `out/0/` has none. Variant b only adds
`(type power)`, so stage 1 step 5 needs no layer-type change.

## B3 still open (R1, BLOCKING): `--threads 4` is refused on this 4-CPU host

The time, heap and attempt-result terms are fixed. But `route.py` line 279 raises "invalid resource bounds" when
threads are more than half of `os.cpu_count()`. This host reports 4 CPUs (`nproc`), so it accepts at most 2. Every
attempt as written would end at setup as `PIPELINE FAILED DRAFT`, with no DSN routed. Heap 4096 is the
`route.py` maximum; the container then takes 4,608 MB of the host's 15 GB.

Fix text, in the Commands table and stage 3 step 1: "`--threads` is min(4, half the host's CPU count), which is 2
on the 4-CPU host of this worktree. The value used and `nproc` are recorded per attempt. A setup failure from
resource bounds is a brief defect and a STOP, not an attempt result."

## B4 resolved: finishing cannot rip, and stage 2 copper is checked after import and after finishing

Stage 3 steps 4 and 5 and the Critical copper preserved row add `--max-rips 0` and the UUID, geometry, layer,
width and net check. If the check fails, finishing is dropped and the result is recorded. This also catches the
dangling-via removal on F.Cu and B.Cu.

## B5 resolved: each critical class has its own stage 2 scope, and an open critical net goes to the first STOP

The stage 2 table states the scope of each class. Two acceptance rows, Critical nets stage 2 and Critical nets
final, follow it. Mounting pads have left the stage 2 classes. An open critical net after stage 3 is now named
under the first STOP.

## R2 BLOCKING: the 44 neck-down areas reach Freerouting as full keep-outs over most open pads

I confirmed this in `out/a/input.dsn`:
- There are 44 `(keepout "" …)` entries on In2.Cu and 44 on In3.Cu. The board definition has keep-outs on F.Cu
  and B.Cu only, so these can only be the neck-down areas. Their copies on F.Cu and B.Cu make up the rest of the
  176.
- `route_kicad.py prepare` passes the board unfiltered to `pcbnew.ExportSpecctraDSN`. A rule area that disallows
  neither tracks nor vias is written as `keepout`, which blocks both wires and vias. It is not ignored.

I take stage 0's own figures as reported: a union of 4,839 mm², 1,454 pad centres on 411 open nets, 1,335 of
1,711 open edges, and 157 FH12 lands touching an area. The areas sit over IC pin rows, the pads that most open
edges must reach. Regenerating the areas (stage 1 step 3) moves 18 of them but does not change how they are
exported. Without a fix, stage 3 would measure the keep-outs, not the board. Stage 1 and stage 2 are not affected.
The stage 2 script does not use the DSN, and `finish_routes.py` blocks only rule areas that disallow tracks.

Deleting the areas from the attempt copies does not work if stage 2 uses neck-down copper. The `.kicad_dru` rules
match by `intersectsArea('pcbgen:osc-jack-right:neckdown')`. Without the areas, 0.15 mm copper becomes a Default
0.20 mm clearance error, and `route.py` refuses the board.

Fix text, stage 3 step 1, the Commands table and a Router input row: "The router input DSN carries no neck-down
keep-out. A study wrapper under `scripts/stack/studies/jr_pilot/` imports `scripts/pcbgen/route.py` and
`route_kicad.py` unchanged and repeats `route.py`'s sequence:
- `project_settings`, then `prepare`, then the prepared DRC gate;
- before the router call, it deletes from `input.dsn` exactly the `keepout` entries whose polygons equal the
  neck-down areas on the copy, matched by layer and vertices; the count must be 4 × the number of areas (176
  today); it records the raw and filtered DSN hashes;
- then `router`, `route_kicad.py finish` and `finalize_native_gate`, as `route.py` does.

The filtered DSN must keep every definition keep-out, the trimmed three, any replacement keep-out and the two
In1/In4 wire keep-outs. A count mismatch is a STOP. The neck-down areas stay on the board, so DRC still applies the
rules. `route.sh` stays the entry if the design authority instead rules that stage 2 uses no neck-down copper. In
that case the attempt copies carry no neck-down area and the result says so."

Either way, the behaviour of Freerouting at a pad inside a keep-out stays NOT RUN and need not be learned.

## The trim basis is a NOTE: use KiCad's native courtyard polygon, with a 53.55 mm² debit

The brief's 53.97 mm² comes from the courtyard box grown by half the line width. Stage 0 trimmed by the native
line-centre polygon: 53.55 mm², leaving 6.82, 10.83 and 14.26 mm² in one piece each. After that trim, no item
names J701701, J701801 or J701901, so both readings pass DRC. The choice changes 0.42 mm² of retained keep-out, not
whether the pilot can run. It still needs one meaning before the Keep-outs row is judged.

Fix text, stage 1 step 2 and the Keep-outs row: "Trimmed by the native B.CrtYd polygon of each connector (line
centre), as KiCad's rule-area test uses it. The debit is 53.55 mm² (53.97 mm² measured to the outer line edge,
recorded for reference). The replacement target stays 54 mm²." Stage 0's first candidate rectangle, 91.76 mm²,
covers it.

## N1 to N9 are all carried into Revision 2

| Note | Where in Revision 2 |
| --- | --- |
| N1 neck-down generator | Commands table; stage 1 step 3 (default mode, re-append byte-equal, diff); NOT RUN list for the IC list |
| N2 edge contact | stage 1 step 2 and a STOP; stage 0 item 10 shows no item after the trim |
| N3 copies and exit codes | copy table at depth two; wrapper records exit 2 or 3 and goes on |
| N4 commands | Commands table (DRC, attempt, replay, finishing) |
| N5 router sees class rules only | closing paragraph of stage 3; Figures row |
| N6 rule order | stage 1 step 4; FH12 escapes row |
| N7 pins and producers | Base table hashes; stage 0 item 7 producer; item 5 free-area bounds |
| N8 wording | FH12 escapes and Planes rows; stage 2 rails; stage 1 step 1 |
| N9 start commit | Start list; Inputs row; tracked-file STOP |

## Project rules are kept

No part moves, the lock and the candidates are read only, KiCad runs only through `scripts/kicad/run.sh`, the
router image stays digest-pinned and offline, and there is no outward action. The R2 wrapper changes no tracked
tool outside the study directory.
