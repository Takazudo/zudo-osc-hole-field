# Via-site census on JR, JL, K, P and EL (DS-311)

Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-via-site-census-brief-20261201.md`, Revision 1 (DS-311).

- Start commit `58eec9bf`, after the regeneration commits. The brief is at `21534ed1`.
- Every board here is an unvalidated draft. Nothing is adopted, limits are ASSUMED, and #318 stays HOLD.
- No copper was added to any candidate, no part moved, and no placement is proposed.
- Records:
  - `stage0.json`: the copies and how the legality applies to each;
  - `census.json`: all boards, the acceptance rows and the JR cross-check;
  - `<board>.json`, the per-pin rows: kept out of the repository, in `/mnt/project-files/osc-fh12-variant/via-census/` (with `SHA256SUMS`) and in the cache; `per-pin-records.sha256` lists them with their hashes;
  - `<board>.svgz`: one picture per board.

## Every acceptance row passes; the run exits 0

| Row | Result |
| --- | --- |
| Inputs | PASS |
| Placement | PASS |
| Coverage | PASS |
| Consistency | PASS |
| JR cross-check | PASS |
| Reproducibility | PASS |
| Exit | PASS |

## P and EL have the lowest share of pins with a greedy site at 2.0 mm (31 % and 32 %); JR, JL and K reach 85 % or more

| Board | Pins in set | Free 1 / 2 / 3 mm | Greedy 1 / 2 / 3 mm | Stacked pairs (different net) |
| --- | --- | --- | --- | --- |
| JR | 2280 | 1983 / 2081 / 2122 | 1862 / 1940 / 1972 | 619 (549) |
| JL | 2385 | 2046 / 2176 / 2230 | 1904 / 2024 / 2074 | 698 (604) |
| K | 13677 | 12303 / 12786 / 12923 | 11523 / 11874 / 11978 | 2983 (2857) |
| P | 494 | 136 / 152 / 154 | 135 / 151 / 153 | 0 (0) |
| EL | 22 | 6 / 7 / 7 | 6 / 7 / 7 | 0 (0) |

- Free: each pin alone on the copy as stored. Greedy: pins by reference, then pad, each placed via and stub kept.
- The set is every SMD pad at an edge end of the complete native ratsnest, refilled in memory.

## P: 343 of 494 pins (69 %) have no greedy site at 2.0 mm; 342 have no site even alone

- Copy: `e1a075ebaf4e478bc39c00c0c5543ab093145e484edba86c5ab96f9e973cc5e9  mnta-osc-control/osc-control.kicad_pcb`.
- Counts: 1082 SMD pins; 451 native open edges; footprints per face B.Cu 194, F.Cu 183; board area 367.1 cm²; 1.346 set pins per cm².
- Greedy at 1.0 mm: 135 of 494 (27 %); free at 1.0 mm: 136.
- No greedy site at 2.0 mm, by main reason: stub at class width 36; via keep-out, pad or clearance 307.
- The copy carries 3978 tracks and 526 vias of earlier copper; they are obstacles here as stored.
- No -12V fill on this board: a -12V pin takes a stub-end via (see stage 0).
- Stacked pairs: 0, 0 on different nets, 0 with a pin of the set.
- Far node pads: NOT RUN; the pilot's scope script (jr_pilot2/s2_scope.py) takes its inverting nodes from JR pilot 2 stage 0 item 7 (front_replace/metrics.py M2 set on JR's extract); it derives none for this board.

Regions, worst first (share of pins with no greedy site at 2.0 mm):

| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |
| --- | --- | --- | --- | --- | --- |
| no region | 343 | 291 | 85 % | 52 | 9.207 |
| E4 | 3 | 2 | 67 % | 1 | 0.529 |
| E1 | 23 | 12 | 52 % | 12 | 3.822 |
| E2 | 26 | 12 | 46 % | 14 | 4.67 |
| E5 | 30 | 11 | 37 % | 19 | 4.521 |
| X1 | 13 | 4 | 31 % | 9 | 0.04 |
| X2 | 13 | 4 | 31 % | 9 | 0.059 |
| H1 | 27 | 6 | 22 % | 21 | 0.216 |
| 3 more in the per-pin record `p.json` | | | | | |

Worst 5 mm cells: x 130, y 265: 9 of 9; x 205, y 325: 9 of 9; x 315, y 255: 8 of 8.

## EL: 15 of 22 pins (68 %) have no greedy site at 2.0 mm; 15 have no site even alone

- Copy: `d0f450b0da5062de581b5641cf6de2f1277a17adec68ec87cd41f158fd978577  boards/cltptm-osc-stage-optical/osc-stage-optical.kicad_pcb`.
- Counts: 420 SMD pins; 22 native open edges; footprints per face B.Cu 6, F.Cu 215; board area 120.9 cm²; 0.182 set pins per cm².
- Greedy at 1.0 mm: 6 of 22 (27 %); free at 1.0 mm: 6.
- No greedy site at 2.0 mm, by main reason: via keep-out, pad or clearance 15.
- The copy carries 2242 tracks and 335 vias of earlier copper; they are obstacles here as stored.
- No -12V fill on this board: a -12V pin takes a stub-end via (see stage 0).
- Stacked pairs: 0, 0 on different nets, 0 with a pin of the set.
- Far node pads: NOT RUN; the pilot's scope script (jr_pilot2/s2_scope.py) takes its inverting nodes from JR pilot 2 stage 0 item 7 (front_replace/metrics.py M2 set on JR's extract); it derives none for this board.

Regions, worst first (share of pins with no greedy site at 2.0 mm):

| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |
| --- | --- | --- | --- | --- | --- |
| no region | 22 | 15 | 68 % | 7 | 0.279 |
| E1 | 0 | 0 | 0 % | 0 | 0.0 |
| E2 | 0 | 0 | 0 % | 0 | 0.0 |
| E3 | 0 | 0 | 0 % | 0 | 0.0 |
| E4 | 0 | 0 | 0 % | 0 | 0.0 |
| E5 | 0 | 0 | 0 % | 0 | 0.0 |
| E6 | 0 | 0 | 0 % | 0 | 0.0 |

Worst 5 mm cells: x 315, y 220: 2 of 2; x 385, y 220: 1 of 3; x 335, y 220: 1 of 2.

## JL: 361 of 2385 pins (15 %) have no greedy site at 2.0 mm; 209 have no site even alone

- Copy: `0e33056effeac4a0a8cabde97698ed5cc4c2c003ff56cc533fa1e3b9c7a12b02  mnta-osc-jack-left/osc-jack-left.kicad_pcb`.
- Counts: 3979 SMD pins; 1799 native open edges; footprints per face B.Cu 569, F.Cu 491; board area 248.4 cm²; 9.601 set pins per cm².
- Greedy at 1.0 mm: 1904 of 2385 (80 %); free at 1.0 mm: 2046.
- No greedy site at 2.0 mm, by main reason: via keep-out, pad or clearance 361.
- 6 set pins are on one-pad parts: the copied legality gives them no direction, so they never get a site.
- Stacked pairs: 698, 604 on different nets, 616 with a pin of the set.
- Far node pads: NOT RUN; the pilot's scope script (jr_pilot2/s2_scope.py) takes its inverting nodes from JR pilot 2 stage 0 item 7 (front_replace/metrics.py M2 set on JR's extract); it derives none for this board.

Regions, worst first (share of pins with no greedy site at 2.0 mm):

| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |
| --- | --- | --- | --- | --- | --- |
| X2 | 103 | 32 | 31 % | 77 | 3.007 |
| no region | 122 | 37 | 30 % | 93 | 2.782 |
| X1 | 103 | 21 | 20 % | 86 | 2.898 |
| O2 | 127 | 25 | 20 % | 110 | 6.068 |
| O4 | 112 | 20 | 18 % | 106 | 5.161 |
| F1 | 120 | 20 | 17 % | 112 | 4.46 |
| O5 | 127 | 20 | 16 % | 114 | 5.406 |
| M5A | 234 | 36 | 15 % | 218 | 2.903 |
| 10 more in the per-pin record `jl.json` | | | | | |

Worst 5 mm cells: x 240, y 180: 6 of 12; x 140, y 110: 6 of 11; x 120, y 110: 6 of 10.

## JR: 340 of 2280 pins (15 %) have no greedy site at 2.0 mm; 199 have no site even alone

- Copy: `f739e8ac9a34e141755c693b77179a087547645389956599003d5fb3df202bd2  mnta-osc-jack-right/osc-jack-right.kicad_pcb`.
- Counts: 3526 SMD pins; 1712 native open edges; footprints per face B.Cu 527, F.Cu 477; board area 196.6 cm²; 11.6 set pins per cm².
- Greedy at 1.0 mm: 1862 of 2280 (82 %); free at 1.0 mm: 1983.
- No greedy site at 2.0 mm, by main reason: via keep-out, pad or clearance 340.
- 6 set pins are on one-pad parts: the copied legality gives them no direction, so they never get a site.
- Stacked pairs: 619, 549 on different nets, 560 with a pin of the set.
- Far node pads (>10 mm): 41 of 156 inverting-node pads on 56 nodes.

Regions, worst first (share of pins with no greedy site at 2.0 mm):

| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |
| --- | --- | --- | --- | --- | --- |
| no region | 125 | 41 | 33 % | 91 | 12.144 |
| A05 | 131 | 24 | 18 % | 113 | 3.16 |
| E1 | 143 | 25 | 17 % | 128 | 3.184 |
| E2 | 143 | 23 | 16 % | 129 | 7.855 |
| A01 | 131 | 20 | 15 % | 121 | 5.344 |
| A03 | 132 | 20 | 15 % | 122 | 4.134 |
| E3 | 86 | 13 | 15 % | 79 | 4.652 |
| A04 | 133 | 19 | 14 % | 121 | 3.106 |
| 9 more in the per-pin record `jr.json` | | | | | |

Worst 5 mm cells: x 375, y 190: 7 of 11; x 340, y 110: 7 of 9; x 340, y 115: 6 of 12.

## K: 1803 of 13677 pins (13 %) have no greedy site at 2.0 mm; 891 have no site even alone

- Copy: `68e34bd5eedbeb1f9dac5f639fdad24c066dad482285955e678b968c07a44e26  mnta-osc-core/osc-core.kicad_pcb`.
- Counts: 14066 SMD pins; 10679 native open edges; footprints per face B.Cu 1668, F.Cu 2105; board area 750.8 cm²; 18.217 set pins per cm².
- Greedy at 1.0 mm: 11523 of 13677 (84 %); free at 1.0 mm: 12303.
- No greedy site at 2.0 mm, by main reason: stub at class width 22; via keep-out, pad or clearance 1781.
- No -12V fill on this board: a -12V pin takes a stub-end via (see stage 0).
- 22 set pins are on one-pad parts: the copied legality gives them no direction, so they never get a site.
- Stacked pairs: 2983, 2857 on different nets, 2978 with a pin of the set.
- Far node pads: NOT RUN; the pilot's scope script (jr_pilot2/s2_scope.py) takes its inverting nodes from JR pilot 2 stage 0 item 7 (front_replace/metrics.py M2 set on JR's extract); it derives none for this board.

Regions, worst first (share of pins with no greedy site at 2.0 mm):

| Region | Pins | No greedy site 2.0 mm | Share | Free 2.0 mm | Set pins per cm² |
| --- | --- | --- | --- | --- | --- |
| no region | 1484 | 617 | 42 % | 937 | 19.06 |
| POWER | 22 | 4 | 18 % | 18 | 0.296 |
| N1 | 120 | 19 | 16 % | 116 | 10.737 |
| F2 | 507 | 73 | 14 % | 494 | 11.498 |
| E5 | 899 | 122 | 14 % | 846 | 9.102 |
| A02 | 83 | 11 | 13 % | 81 | 1.33 |
| A03 | 83 | 11 | 13 % | 80 | 1.999 |
| A04 | 83 | 11 | 13 % | 76 | 1.282 |
| 24 more in the per-pin record `k.json` | | | | | |

Worst 5 mm cells: x 145, y 275: 13 of 19; x 315, y 230: 10 of 21; x 175, y 275: 9 of 18.

## JR cross-check: 1862 of 2280 here against the pilot's 949 of 1395; the pilot counted after its stage 2 copper

The census counts 1862 of 2280 on the stored JR copy; the pilot counted 949 of 1395 after its stage 2 copper. The sets differ by 885 pins that the pilot's stage 2 copper had already joined (or touched), which leave its open-edge set; 670 of them get a census site. On the 1395 pins in both sets, the census places 1192 against the pilot's 949: 251 pins get a site only on the bare copy, where the pilot's stage 2 tracks and vias (escapes, M1 links, rail taps, M2 nodes, distribution, M3) stood in the way. 8 get one only in the pilot: 7 have a site alone on the copy but lose it to an earlier census via (the census places vias for pins the pilot's copper had already joined), and 1 have no site alone on the stored copy (the pilot's stage 1 had trimmed three B.Cu keep-outs, BCu-1, BCu-19 and BCu-31, before its stage 2b). Both use the same legality and the same 1.0 mm reach.

- Pins in both sets: 1395. Placed in both 941, census only 251, pilot only 8, neither 195.
- Pilot pins not in the census set: 0.

## Stage 0: five copies named, each equal to its hash line; one legality term has no object on K, P and EL

The stage 2b terms apply on all five boards with their own rule values. The one term that differs in object is the -12V fill: JR and JL have a -12V In3.Cu fill and the term applies as in the pilot; K, P and EL have no -12V fill, and a -12V pin takes a stub-end via as the pilot gives +5V and every other net. The pilot's degenerate own-axis for a one-pad part (no other pad, so no direction) is kept as copied and counted per board.

- JR: `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-right`. Alternatives: `mount-agnd/boards/mntra-osc-jack-right`: refilled scratch copy of the DS-304 refill check, not a candidate; `jr-pilot2/branch-a, branch-b`: pilot results carrying study copper; the brief names the pilot base mnta.
- JL: `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-jack-left`. Alternatives: `mount-agnd/boards/mntra-osc-jack-left`: refilled scratch copy of the DS-304 refill check, not a candidate.
- K: `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-core`. Alternatives: none.
- P: `/mnt/project-files/osc-fh12-variant/mount-agnd/boards/mnta-osc-control`. Alternatives: `clt-pad-trim/boards/cltpt4-osc-control`: later (DS-308) but its FH12 mounting pads are unconnected-(...), not AGND, so it is not a mount-AGND candidate; `mount-agnd/boards/mntra-osc-control`: refilled scratch copy of the DS-304 refill check, not a candidate.
- EL: `/mnt/project-files/osc-fh12-variant/clt-pad-trim/boards/cltptm-osc-stage-optical`. Alternatives: `mount-agnd/boards/mntp-osc-stage-optical`: qualifies (the cut EL board beside the AGND EL schematic, DS-304); the later copy is taken, as the brief says.

## NOT RUN

- Routing of any kind, and any channel or layer capacity estimate.
- Placement changes and placement proposals.
- Electrical checks, the fabricator's review, physical fit.
- Measure 6 on JL, K, P and EL: the pilot's scope script has inverting nodes only for JR (pilot stage 0 item 7).
- Native DRC of any census site: the vias and stubs are never written to a board; the legality is the pilot's shapely check.

## How to reproduce

From the repository root:

1. Seed `.circuit-cache/via-census-<board>/` from the durable folders named in `stage0.json`.
2. `bash scripts/stack/studies/via_site_census/run_census.sh .circuit-cache/via-census-run/r2/out .circuit-cache/via-census-run/r2/out .circuit-cache/via-census-run/r2`
3. `bash scripts/stack/studies/via_site_census/run_census.sh scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins .circuit-cache/via-census-run/rec`
4. Copy `.circuit-cache/via-census-run/rec/pins/*.json` to `/mnt/project-files/osc-fh12-variant/via-census/` and write its `SHA256SUMS`.
5. `python3 scripts/stack/studies/via_site_census/stage0.py .circuit-cache/via-census-run/rec/inputs-before.json .circuit-cache/via-census-run/rec 58eec9bf scripts/stack/studies/via_site_census/stage0.json`
6. `python3 scripts/stack/studies/via_site_census/aggregate.py scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins /mnt/project-files/osc-fh12-variant/via-census .circuit-cache/via-census-run/r2/out .circuit-cache/via-census-run/rec/inputs-before.json .circuit-cache/via-census-run/rec/inputs-after.json 58eec9bf scripts/stack/studies/jr_pilot2/prefan.json`
7. `python3 scripts/stack/studies/via_site_census/readme.py scripts/stack/studies/via_site_census .circuit-cache/via-census-run/rec/pins`
