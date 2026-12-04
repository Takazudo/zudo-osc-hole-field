# JR pilot 6b: swap pass rerun on the refilled basis (DS-321)

Brief: `mc04-jr-pilot6b-swap-rerun-brief-20261204.md`, Revision 1. Start commit `71cbaa31`. Every board here is an unvalidated draft scratch study on the eight-layer copy; nothing is order-ready, validated or released.

## Refilled open edges went from 293 to 282 with 11 swaps kept

Pilot 6 ended at 286 from 293. Each kept swap closes one refilled open edge: True (after = before - kept: True).

## Queue equals pilot 6's 293 open edges, none on a plane-joined net

293 edges, equal edge for edge (net, length, both ends (item and position)); 2 inverting-node edges; by sort {'no via site': 177, 'no channel': 116}; by net class {'Default': 278, 'Ground': 9, 'Rails': 6}.

## 3920 trials on 496 edges in 14403 s of process time; safety stop reached

Passes: {"1": {"swaps_kept": 11}, "2": {"swaps_kept": 0}}. Edges not reached at the safety stop: 79. Kept by edge net class {'Ground': 1, 'Default': 10}, by edge sort {'no channel': 9, 'no via site': 2}; lifted net class {'Default': 11}.

## Classes 1 to 6 and 8 unchanged item for item (8495 items)

Class 7 and 9 copper not lifted: 23134 items, missing 0, changed 0. Added by net class {"Default": {"length_mm": 769.8733, "vias": 43, "segments": 838}, "Ground": {"length_mm": 0.3828, "vias": 1, "segments": 2}}; removed {"Default": {"length_mm": 383.1531, "vias": 12, "segments": 380}}.

## DRC: 0 errors, 0 parity items, no forbidden type

Final refill DRC warnings 662; counts capped at 199: silk_over_copper/warning, silk_overlap/warning, via_dangling/warning. Uncapped dangling vias 278 of 3228. Footprint poses against the 8L copy: {"reference": ".circuit-cache/jr-pilot6b-start/8l-copy/osc-jack-right.kicad_pcb", "board": ".circuit-cache/jr-pilot6b-swap/osc-jack-right.kicad_pcb", "footprints": 1004, "missing": 0, "added": 0, "moved_rotated_or_flipped": 0, "uuid_changed": 0, "lock_changed": 0}.

## Final open edges: 282 (175 no via site, 107 no channel)

Per region (open edges, no via site, no channel):

| Region | Open | No via site | No channel |
| --- | --- | --- | --- |
| A01 | 11 | 10 | 1 |
| A02 | 12 | 8 | 4 |
| A03 | 19 | 16 | 3 |
| A04 | 19 | 17 | 2 |
| A05 | 12 | 9 | 3 |
| A06 | 14 | 6 | 8 |
| E1 | 14 | 9 | 5 |
| E2 | 16 | 14 | 2 |
| E3 | 13 | 8 | 5 |
| E4 | 18 | 15 | 3 |
| E5 | 19 | 8 | 11 |
| E6 | 26 | 7 | 19 |
| M4A | 22 | 14 | 8 |
| M4B | 38 | 23 | 15 |
| N1 | 1 | 1 | 0 |
| W1 | 16 | 10 | 6 |
| no region | 11 | 0 | 11 |

## Second run byte-identical over the first 50 queued edges (the record run took more than 3,600 s of process time)

Record: `repro-r1.json` in the durable logs.

## Scripts copied from pilot 6 at 71cbaa31; changes beyond paths are listed in result.json

`s6b_clusters.py`, `s6b_repro.py`, `s6b_result.py` and the wrappers are new. `scripts/pcbgen/` is not edited.

## 4 attempts disclosed

- tooling check run in .circuit-cache/jr-pilot6b-swap-dev (swap.sh with MAX_EDGES 3), before the record run: completed: queue equal to pilot 6 (293), 20 trials, 1 swap kept, refilled open edges 293 -> 292, DRC 0 errors and 0 parity, classes 1 to 6 and 8 unchanged; not a result (77 s process time of the swap script; 210 s under heavy-guard; 662 s wall with the queue wait)
- record swap run in .circuit-cache/jr-pilot6b-swap: completed at the safety stop (trial 3,920), no interruption; 11 swaps kept (14,403 s process time; heavy-guard secs 14,626; 29,471 s wall including about 14,800 s queued behind a wt-b heavy run)
- replay in .circuit-cache/jr-pilot6b-r1 (first 50 queued edges): byte-identical to the record run's proposal at queue entry 50 (1,300 s process time; heavy-guard secs 1,451; 4,249 s wall)
- stage 3 of the final board (run3.sh): completed, no interruption (heavy-guard secs 255; 610 s wall)

## NOT RUN: 7 items

- any electrical check: current in a 0.15 mm track, crosstalk, return paths, stability
- the fabricator's review of 0.15 mm track and spacing at 2 oz copper
- part shifts and any placement change
- a smaller signal via; via in the pad for signal pins
- the eight-layer stackup itself; cost; no quote is requested
- finishing by finish_routes.py
- JL, K, P and EL routing

## What the swap pass can and cannot close

Pass 1 records 293 queued edges; outcomes over both passes: {'edge never completed': 381, 'swap kept': 11, 'lifted connection could not be rerouted': 103, 'safety stop': 1, 'not reached': 79}.

| Sort | edge never completed | lifted connection could not be rerouted | not reached | safety stop | swap kept |
| --- | --- | --- | --- | --- | --- |
| no channel | 66 | 41 | 0 | 0 | 9 |
| no via site | 163 | 12 | 0 | 0 | 2 |

- Closed: 11 edges, where lifting one class 7 or 9 connection made room and that connection found another path.
- No candidate: 0 edges had no liftable class 7 or 9 Default-class copper of another net within 5.0 mm of the edge box; the swap pass cannot act on them.
- Edge never completed: 229 edges stayed open with every candidate lifted in turn; trial causes {'no channel': 1713, 'budget': 119}. Removing one connection did not open a path for them.
- Lifted connection could not be rerouted: 53 edges completed in a trial, but the lifted connection then found no path, so the board was restored.
- Not reached: 79 edges.

