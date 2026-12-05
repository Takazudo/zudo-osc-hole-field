# JR pilot routing brief review: ADMIT AFTER FIXES (5 blocking, 9 notes)

2026-12-01. Independent review of `mc04-jr-pilot-routing-brief-20261201.md`, Revision 1 (DS-296), SHA-256
`b34e3e0c…bc8aca8b`, 164 lines, at head `86098354` of `local/cloud-engineering-20261127`. Read-only, except this
file. Run: `pnpm circuit:check` (PASS before and after) and read-only text and JSON probes of the repository and of
a scratch copy of the JR rule copy board taken from `/mnt/project-files/osc-fh12-variant/stage3-rules/`.
NOT RUN: KiCad, DRC, ratsnest, Freerouting and any routing script, because a brief review executes nothing.
Every board named here is an unvalidated draft.

The aims, the counts and the project-rule terms are right. Five terms cannot be executed as written with the
repository's tools: `route.sh` refuses to route the prepared copy, nothing keeps Freerouting off In1 and In4, the
180 s router limit makes "kept session file" unlikely to exist, `finish_routes.py` can remove or rip stage 2
copper, and the critical-net gate does not say what "fully connected" means at which stage.

## The brief's figures match the repository and the durable inputs

| Term | Found |
| --- | --- |
| Stage 3 hash list | `boards.sha256`, 175 entries (file `21db265f…`) |
| Rule copy hash list | `fh12s3r-boards.sha256`, 178 entries (file `bba71fee…72fa9e`, as the land clearance README cites) |
| JR board in both copies | byte-equal (`482024a5…`); only `.kicad_dru` differs |
| Lock | `297300b0…5b88dbe8`, byte-equal at head |
| Keep-outs | 43 `future-output-protection-BCu-*` areas in `design/boards/osc-jack-right.json`, 494.28 mm² in total; BCu-1, BCu-19 and BCu-31 are 28.49 mm² each |
| Overlaps | 21.77 + 17.88 + 14.32 = 53.97 mm² (`fh12_land_clearance/README.md`) |
| `items_not_allowed` on JR | 14 (`breakdown.json`): 3 footprint items, 11 pad items at J701701 and J701901 |
| FH12 on JR | 7, all FH12-40S on B.Cu: J701301, J701401, J701501, J701601, J701701, J701801, J701901 (links L01 to L07) |
| Mounting pads | 14 (MP1 and MP2 on each), today on `unconnected-(J7xxxxx-MOUNT-PadMPn)` nets |
| Spare lands | none unconnected; every non-signal land is already AGND (20 to 28 per connector) |
| Copper on the copy | 0 segments, 0 arcs, 0 vias; 5 owned pours with stable UUIDs; 44 neck-down areas; 106 keep-outs from the definition |
| Classes | copy `.kicad_pro` equals the definition: Default 0.2/0.2, Rails 0.4/0.25 (+12V, −12V, +5V), Ground 0.5/0.25 (AGND) |
| Netlist and allocation | `.circuit-cache/fh12-variant/run/netlists/osc-jack-right.net` `045508fa…` and `link-net-allocation-candidate.json` `8c1bee03…`, both equal to `link-check-stage3.json` inputs |
| Owner bundle | `component-hirose-fh12-0-5sh` exists; MP1/MP2 are `metal_fitting`, net `UNASSIGNED`; nothing forbids AGND |

## B1 BLOCKING: `route.sh` will not start the router while the 14 mounting-pad parity items exist

`route.py` runs DRC on the prepared board and raises "Prepared DRC has rule or schematic-parity errors" when
`schematic_parity_issues` or error-severity `rule_errors` are non-zero (lines 329 to 331). Stage 1 step 3
deliberately creates 14 parity items, so every attempt ends `PIPELINE FAILED DRAFT` with no DSN routed. Any
error-severity item left by stage 2 (for example an untrimmed `items_not_allowed`) has the same effect.

Fix text: "Stage 1 step 3 moves to stage 3, after the last router import and `finish_routes.py`, before the final
refill and DRC. The prepared DRC that `route.sh` runs must show 0 parity items and 0 error-severity rule items; if
it does not, that attempt is recorded as not run, with the items listed, and counts as a failed row. Stage 2 step 2
(mounting pads to AGND) moves with it. The mounting-pad parity row applies from that point."

## B2 BLOCKING: nothing in the pipeline keeps Freerouting signals off In1 and In4

All six copper layers are type `signal` on the copy, `route.py` has no layer option, and the DSN export offers
In1 and In4 to Freerouting. The Planes row (0 signal tracks on In1 and In4) and the In1/In4 STOP would then fail
for reasons the brief does not control.

Fix text: "Stage 1 adds step 6: two rule areas over the board outline, on In1.Cu and on In4.Cu, named
`jr-pilot:no-signal:In1.Cu` and `jr-pilot:no-signal:In4.Cu`, disallowing tracks only (vias, pads and zone fills
allowed). They are recorded in `prep.json` and listed in the Keep-outs row as added. Stage 0 confirms from the
exported DSN of a scratch copy that both layers carry a wire keep-out." (Changing the layer type to `power` on the
copy is the alternative; whichever is chosen is written in the brief.)

## B3 BLOCKING: the 180 s router limit makes a kept session file unlikely, and the brief allows no other limit

`router.env` holds `ROUTER_TIMEOUT_SEC=180` and `ROUTER_HEAP_MB=2048`; it has no thread setting (the default is
half the host CPUs, at most 6). On timeout `route.py` kills the container, imports nothing and keeps no SES
(`TIMEOUT DRAFT`, exit 3). The 3 × 10 dense fixture needed 266 s under a 300 s limit
(`fixtures/dense-slice-report.json`); JR has 1,004 footprints. The Reproducibility row then has nothing to replay.

Fix text: "Stage 3 runs `route.sh osc-jack-right --board <copy> --threads <N> --timeout-sec <T> --heap-mb <H>` with
N, T and H stated in the brief (heap at most 4096 per `route.py`). A `TIMEOUT DRAFT` or `ROUTER FAILED DRAFT` is
an attempt result, recorded with its log; if no attempt yields a session file, Completion reports the stage 2
board and the Reproducibility row is NOT RUN with that reason."

## B4 BLOCKING: `finish_routes.py` can rip up or delete stage 2 copper

`finish_routes.py` protects only Rails and Ground nets from rip-up (`--max-rips` default 12); link nets,
inverting nodes and jack nets are signal nets and may be ripped. Its dangling-item pass counts via links on F.Cu
and B.Cu only, so a signal via from F.Cu or B.Cu to an inner-layer track can be removed as a stub. It also ignores
the `.kicad_dru` rules. Nothing in the brief checks that stage 2 copper survives stage 3.

Fix text: "`finish_routes.py` runs with `--max-rips 0`. Stage 3 checks that every stage 2 track and via UUID is
present with unchanged geometry, layer, width and net after import and after finishing; a missing or changed item
fails the Critical nets row. Add this as a row: Critical copper preserved."

## B5 BLOCKING: the critical-net gate does not say what must be complete by when

Stage 2 routes escapes "to a via or onward" and jack and pot nets only "to their first part", while the
Acceptance row requires every stage 2 net "fully connected". Link nets are most of JR's signal nets (118 signal
lands), so a literal reading makes stage 2 route nearly the whole board by script. A critical net left open after
stage 3 is neither a listed STOP nor the Completion exception, yet the Exit row makes it a non-zero exit.

Fix text: "Stage 2 gates each class on its own scope: escapes reach a via or a track end clear of the land row;
mounting pads (after B1, in stage 3), bypass pairs and inverting nodes are complete pad to pad; rails reach their
plane or Rails track; jack and pot nets reach their first part. After stage 3, every critical net is complete or
is listed under the first STOP with the part and the move that would clear it. Acceptance row Critical nets reads
the same."

## N1 NOTE: the neck-down generator can target the copy, but it overwrites the rule file and its IC selection writes `design/`

`neckdown_areas.py osc-jack-right --board <copy>` redraws the 44 areas from today's pad positions of the listed
ICs, so it follows today's placement. It rewrites `<board>.kicad_dru` with the neck-down text only, dropping rule 1
and rule 2. `--select` writes `design/partition/neckdown-areas.json`, which the brief forbids. Suggested text:
"Only the default mode is used; the DS-290 comment, rule 1 and rule 2 are re-appended byte-equal from the rule copy
and the file is diffed; a new IC list is reported, not written."

## N2 NOTE: a zero-margin trim leaves the footprint and the keep-out sharing an edge

The keep-outs disallow footprints, and 3 of the 14 items are footprint items. Whether KiCad 10.0.6 reports a
courtyard that only touches a rule area is not established here. If it does, `items_not_allowed` 0 and "no margin"
conflict; the brief should say that this case is returned to the design authority, not resolved by a margin.

## N3 NOTE: attempts need separate copies, two directories below the root

`route.py` edits the board in place and reuses `routing-work/` beside it. Each attempt should start from its own
copy of the stage 2 board, at a path like `.circuit-cache/jr-pilot-a1/`. The fp-lib-table uses
`${KIPRJMOD}/../../`, so a deeper folder gives spurious `lib_footprint_issues` (`scripts/pcbgen/README.md`).
`route.sh` exits 2 or 3 on an incomplete or timed-out run; the wrapper should record that, not abort.

## N4 NOTE: replay and DRC entries should be named

`check.sh` takes only a board id and writes under `boards/<id>/reports/`, so "check.sh-equivalent" should be
spelled out as the `kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all` call through
`scripts/kicad/run.sh`, plus `ratsnest.py`. Replay from a session file is `route_kicad.py finish osc-jack-right
--board … --ses … --stats …` through `scripts/kicad/run.sh`.

## N5 NOTE: Freerouting and `finish_routes.py` do not see rule 1, rule 2 or the neck-down rule

The DSN carries class rules only, so the router keeps 0.20 or 0.25 mm at FH12 lands and never necks down. The
"neck-down use" figure will come from stage 2 copper only; the README should say so.

## N6 NOTE: the rule 2 precedence reason is order, not strictness

KiCad uses the later matching custom rule, so rule 2 sets 0.20 mm inside a neck-down area because it is last,
not because it is stricter. The outcome stands as DS-295 recorded. Rule 2 also lowers Rails and Ground tracks to
0.20 mm against an FH12 land; the FH12 escape row should name that as the expected relaxation.

## N7 NOTE: inputs and producers should be pinned by hash and path

The Base row "the records named in `link-check-stage3.json`" should give the netlist and allocation hashes above.
M1 pairs, M2 pad sets and M3 nets should name their producer (`scripts/stack/studies/front_replace/metrics.py` or
the record that holds them). "Free rear area" in stage 0 item 5 should state its bounds: B.Cu, inside the
`future-output-protection` reserve `[177.5, 143, 310, 161]` (panel frame), clear of every courtyard, pad and
remaining keep-out.

## N8 NOTE: wording to correct

- FH12 escapes row: "0 `clearance` items at an FH12 other than none" has no meaning; say "0 `clearance` items with
  an FH12 pad as either item".
- Planes row: name the zones (`agnd_plane` In1.Cu, `+12V_plane` In4.Cu); the F.Cu and B.Cu AGND surface fills will
  not be one area. Add the −12V fill on In3 to the island count.
- Stage 2 step 4: local reference nets are Default class, not Rails; say which width they take.
- Stage 1 step 1 is a no-op on today's copy (no tracks, arcs or vias).

## N9 NOTE: the regeneration commit sits outside the study path

`regen-all.sh` may need a commit outside `scripts/stack/studies/jr_pilot/`. The brief should record the start
commit after that commit, so the Inputs row and the "tracked file outside the study directory" STOP apply from
there.

## Project rules are kept

No part moves, the lock is read only, KiCad runs through `scripts/kicad/run.sh`, the router is the digest-pinned
image offline (`route.py` rejects an unpinned image), and the only writes outside the repository go to the project
mount. No fabrication files or outward actions are asked for. Nothing is called validated.
