# A11 T4 feasibility: JL re-seat for the L07 20.48 mm site (DS-390)

This is an unvalidated draft study. The board here is a scratch board, not a candidate. Nothing is adopted, and #318 stays HOLD. No tracked board, definition or pose file is changed.

## Verdict: PASS

All seven parts are seated: U109, U3201, U3202, C118, C3204, C3206 and C3207. The re-seat moves 24 parts and leaves 0 courtyard overlaps. On the scratch board, the JL CI gate reports 0 errors and parity 0. The warning set is the same as on an unchanged copy (447 warnings, 499 unconnected).

| Check | Base copy | Scratch board |
| --- | --- | --- |
| DRC errors | 0 | 0 |
| Schematic parity | 0 | 0 |
| Warnings (same types and counts) | 447 | 447 |
| Unconnected | 499 | 499 |

- **Rule rows:** all 12 rows of the three ICs hold on the same face. The largest is C3206 at 2.917 mm against 3.0, and C3201 at 4.538 mm against 5.0.
- **Lock rows:** none moved. `placements.lock.json` is byte-equal.
- **Faces changed:** six parts not in the seven go to F.Cu (DH117, R3201, R3206, R3208, RB1406, RB1408). The largest single move is 31.7 mm (R3207).
- **Under L07's own tail:** U3201 and D3201 lie there. The gate only lists parts under a link's own tail. Their heights are NOT RUN.
- **Not run:** routing and the JL fan-out study.

## Why a group re-seat was needed

No position for U3202 exists in B2 apart from one window below the L07 field: x 66.75–69.5, y 144.4–149.55. This holds on either face, even with every movable part ignored. In that test only the fixed items count: jacks, panel pins, other links' fields and tails, keep-outs and holes. The study therefore seats U3202 there first and evicts the parts in its way. Its eight rule partners are seated next to it. U109 and U3201 follow, and the evicted parts are re-seated last.

## Files

| File | Role |
| --- | --- |
| `plan.py` | Host model: courtyards, regions, keep-outs, link rectangles, DS-339 rows |
| `fixedfit.py` | Fixed-obstacle fit raster (0.05 mm) |
| `pack.py`, `pack2.py` | Packer: anchors with eviction, then singles |
| `export.py` | Independent host check and the oracle move list |
| `apply.py` | Oracle (KiCad 10.0.6): writes the scratch board and checks that nothing else changed |
| `dump_zones.py` | Oracle: rule areas of the base board |
| `scratch_drc.sh` | Builds the scratch board and runs the CI DRC gate |
| `records/feasibility.json` | Inputs with hashes, the moves, rows, checks and DRC summaries |

## Reproduce

```sh
bash scripts/kicad/run.sh python3 scripts/stack/studies/k_link_slots_prep/k_extract.py boards/osc-jack-left/osc-jack-left.kicad_pcb .circuit-cache/a11-t3/jl-extract.json
bash scripts/kicad/run.sh python3 scripts/stack/studies/a11_t4_feasibility/dump_zones.py boards/osc-jack-left/osc-jack-left.kicad_pcb .circuit-cache/a11-t4/jl-zones.json
uv run --with-requirements scripts/pcbgen/numerical-requirements.txt python scripts/stack/studies/a11_t4_feasibility/pack2.py U3202,U109,U3201   # about 30 min
uv run --with-requirements scripts/pcbgen/numerical-requirements.txt python scripts/stack/studies/a11_t4_feasibility/export.py
bash scripts/stack/studies/a11_t4_feasibility/scratch_drc.sh
```

Earlier packer runs failed: rigid group moves, then anchors without partner eviction. The zone dump was taken from a byte-identical copy of the board (same Git blob). The tracked scripts are the scripts that ran, with only their paths made relative to the repository. `export.py` from this folder reproduces the move list byte for byte.

## Tail keep-out rerun (DS-391 (3)): PASS, U3201 and D3201 clear of L07's tail

The height check is NOT RUN: U3201 (TMUX7412FRRPR) has a 0.8 mm maximum height in its owner bundle, but D3201 (BAV199,215) has none, and the height of the L07 cable tail over the board is not sourced. The packer therefore ran again with L07's own tail rectangle as a B-face keep-out (`A11T4_TAIL_KEEPOUT=1`, work folder `.circuit-cache/a11-t4k`).

- 23 parts move (R3203 no longer moves), plus J700701. Courtyard overlaps 0; all 12 DS-339 rows within their caps on the same face; no lock row.
- Scratch JL CI gate: errors 0, parity 0, warnings 447, unconnected 499.
- RB1407, which this re-seat does not move, lies under the L07 tail in the base, in the first run and here. The first record listed only moved parts and missed it. It is listed for a ruling.
- Records: `records/feasibility-tail-keepout.json` and its move list `records/moves-tail-keepout.json`.

## RB1407 keep-out rerun (DS-393 (2)): PASS, becomes the moves file

The tail rectangle is now a keep-out for every part, RB1407 included. `pack2.py extra RB1407` starts from the tail keep-out solution (`A11T4_FROM=.circuit-cache/a11-t4k`) and re-seats RB1407 alone, in work folder `.circuit-cache/a11-t4k2`. RB1407 moves 2.658 mm on B, from (65.375, 129.0) to (63.375, 127.25), rotated 90 degrees. The other 23 moves are unchanged.

- 24 parts move, plus J700701. Courtyard overlaps 0; all 12 DS-339 rows within their caps on the same face; no lock row.
- Oracle apply fails []; scratch JL CI gate: errors 0, parity 0, warnings 447, unconnected 499.
- `under_tails.py` lists every B-face part under a JL link tail, moved or not. Under the L07 tail: base C3203, C3205, C3206, C3207, R3213, RB1406, RB1407, U3201, U3202; first run D3201, RB1407, U3201; tail keep-out run RB1407; this run none. J700301 and J700801 sit at the root of their own tails in every case.
- Cable over parts is NOT RUN for every link, behind one release gate (RG-A11-CABLE-OVER-PARTS): cable heights over the front boards and some part heights are not sourced.
- Records: `records/feasibility-rb1407.json` and its move list `records/moves-rb1407.json`. The earlier records now list every part under the tail, and the tail keep-out record cites the link-gate file it actually read (3b3fe31a).

```sh
A11T4_TAIL_KEEPOUT=1 A11T4_WORK=.circuit-cache/a11-t4k2 A11T4_FROM=.circuit-cache/a11-t4k uv run --with-requirements scripts/pcbgen/numerical-requirements.txt python scripts/stack/studies/a11_t4_feasibility/pack2.py extra RB1407
A11T4_TAIL_KEEPOUT=1 A11T4_WORK=.circuit-cache/a11-t4k2 uv run --with-requirements scripts/pcbgen/numerical-requirements.txt python scripts/stack/studies/a11_t4_feasibility/export.py
A11T4_WORK=.circuit-cache/a11-t4k2 A11T4_CAND=.circuit-cache/a11t4k2-cand bash scripts/stack/studies/a11_t4_feasibility/scratch_drc.sh
```
