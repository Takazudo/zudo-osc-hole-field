# Fixing list of the flat-link stack as ruled (ST-08 attempt a2, part 1)

Task `osc-stack-20261114/ST-08 a2 part 1`. The list is the ruled input [`ruled-list.json`](ruled-list.json) (decision rows DS-72 to DS-76); this study checks it and does not choose it. **Status: generated paper check on unvalidated drafts.** Every figure is a courtyard-level count of the board files; nothing is a copper clearance, a DRC, a fit, a strength or a strain result, and nothing is adopted. Coordinates are in the panel frame of the placement lock, the same on K and on the front board; KiCad file coordinates add the lock's translation.

- [`fixing-sites.json`](fixing-sites.json): `fixings` (every fixing of K with `active`), `reserve`, `alternatives`, `access_holes`, `screw`, `region_scans`, `coverage` and the pins of every input.
- `scripts/stack/fixings/fixings.py` writes both files (`--check` fails on a stale file or on any checker finding); `fixings_check.py` is the checker; `test_fixings.py` holds the tests.

## NEEDS_DESIGN: 0 findings on the ruled sleeves

| Sleeve | Finding |
| --- | --- |

| Result | Value |
| --- | --- |
| Fixings of K | 22: 18 posts and 4 sleeves (2 long, 2 short) |
| Fastener operations | 44 (36 post screws, 4 sleeve screws, 4 nuts; DERIVED: a post takes a screw from each board; a sleeve one screw and one nut) |
| Delivered plate (10 long, 6 short) | covers the list |
| Dropped sites of DS-45 | 12, none active |
| Farthest point of K from a fixing | 93.61 mm at (4, 247) (posts only: 156.09 mm at (314, 8)) |
| Movement limit of DS-72 | NOT RUN on this list until ST-03 attempt a6 reports |

## The ruled sleeves: 4 pass, 0 fail the panel-side, pad, hole, keep-out and 70 mm screens

| Sleeve | xy | Front board | Boards pierced | Gap, mm | Nearest other fixing | mm | Edge clearance, mm | Decision | Findings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| SLV-R1 | (159, 38) | JL | K, JL | 19.0 | SLV-U2 | 86.14 | 17.50 | DS-73 (reserve); DS-383 (2), DS-385, DS-389: replaces SLV-U1 | none |
| SLV-U2 | (244, 24) | JR | K, JR | 19.0 | SLV-R1 | 86.14 | 4.00 | DS-73, DS-76 | none |
| SLV-L1 | (93, 276) | P | K, P | 17.0 | POWER-P-AGND2 | 101.15 | 16.00 | DS-74, DS-76 | none |
| SLV-L2 | (244, 230) | P | K, P, EL | 17.0 | POWER-JR-AGND1 | 70.00 | 21.26 | DS-74, DS-76 | none |

Reserve and alternatives, screened the same way against the list (an alternative in place of the sleeve it replaces):

| Site | Role | xy | Decision | Nearest other fixing | mm | Displaced parts | Without a free position | Findings |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ALT-L1-A | alternative for SLV-L1 | (97, 276) | DS-74 | POWER-P-AGND2 | 101.01 | 8 | U1513 | none |
| ALT-L1-B | alternative for SLV-L1 | (101, 276) | DS-74 | POWER-P-AGND2 | 101.03 | 11 | U1513, U8410 | none |
| ALT-L2-A | alternative for SLV-L2 | (261, 227) | DS-74 | POWER-JR-AGND2 | 67.00 | 7 | U4211 | POWER-JR-AGND1 within 70 mm (69.00 mm); POWER-JR-AGND2 within 70 mm (67.00 mm); POWER-JR-AGND3 within 70 mm (69.25 mm) |

Dropped: JL-SUP-1 (board edge of K within 2.00 mm), JL-SUP-2 (board edge of K within 2.00 mm), JL-SUP-3 (POWER-JL-+12V within 70 mm (40.08 mm); POWER-JL--12V within 70 mm (55.08 mm)), JR-SUP-1 (SLV-U2 within 70 mm (67.52 mm)), JR-SUP-2 (no site conflict), JR-SUP-3 (POWER-JR-AGND2 within 70 mm (54.63 mm); POWER-JR-AGND3 within 70 mm (39.66 mm); panel hardware (led) D1809 on JR (courtyard 2.39 mm)), K-SUP-3 (POWER-JL-+12V within 70 mm (33.50 mm); POWER-JL-+5V within 70 mm (67.50 mm); POWER-JL--12V within 70 mm (50.50 mm); hole MH_JL-SUP-4 on JL (courtyard 0.40 mm)), K-SUP-4 (POWER-JR-AGND1 within 70 mm (67.00 mm); POWER-JR-AGND2 within 70 mm (50.00 mm); POWER-JR-AGND3 within 70 mm (33.00 mm); hole MH_JR-SUP-4 on JR (courtyard 0.40 mm); panel hardware (led) D18101 on JR (courtyard 2.58 mm)), K-SUP-5 (panel hardware (pot) RV105 on P (courtyard 1.25 mm, rear pad 1.70 mm)), K-SUP-6 (SLV-L2 within 70 mm (68.74 mm); panel hardware (led) D11805 on EL (courtyard 1.83 mm); panel hardware (pot) RV1805 on P (courtyard 1.25 mm, rear pad 1.70 mm)), K-SUP-7 (hole MH_P-SUP-3 on P (courtyard 1.90 mm); panel hardware (pot) RV108 on P (courtyard 1.25 mm, rear pad 4.65 mm)), K-SUP-8 (SLV-L2 within 70 mm (60.60 mm); panel hardware (pot) RV1508 on P (courtyard 0.00 mm, rear pad 0.00 mm)).

## Parts in the sleeve keep-outs: 17 movable footprints, 6 without a free position within 12 mm, 5 of them not assigned by a decision (authority: 12 and 3)

Method of ST-04: courtyard box against the keep-out circle (r 4.05 mm on K, r 3.75 mm on a front board and on EL, both faces); the nearest free position is the smallest shift (0.25 mm steps, 24 directions, up to 12 mm) that clears every active fixing, every other footprint on its faces and the outline by 0.3 mm, tested at the rounded position that is retained.

| Fixing | Board | Reference | Footprint | Courtyard from centre, mm | Origin | Nearest free origin | Shift, mm | Ceramic 0805+ within 5 mm |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| POWER-JR-AGND3 | K | C4410 | C1206 | 4.60 | (278.14, 167.41) | (278.39, 167.843) | 0.50 | yes |
| SLV-R1 | JL | C8117 | C0603 | 0.29 | (159.75, 39.25) | - | none within 12 mm | no |
| SLV-R1 | JL | D8223 | SOD-123 | 3.29 | (155.35, 33.625) | (158.391, 22.275) | 11.75 | no |
| SLV-R1 | JL | R8105 | R0603 | 2.37 | (161, 41.25) | - | none within 12 mm | no |
| SLV-R1 | JL | R8106 | R0603 | 2.34 | (157.5, 41.25) | - | none within 12 mm | no |
| SLV-R1 | JL | U8103 | TI_RRP0016A | 0.00 | (158.78, 35.77) | - | none within 12 mm | no |
| SLV-R1 | K | C128 | C0603 | 3.42 | (164.04, 39.36) | (164.79, 39.36) | 0.75 | no |
| SLV-R1 | K | C205 | C0805 | 1.58 | (159.15, 34.21) | (156.15, 29.014) | 6.00 | yes |
| SLV-R1 | K | C220 | C0603 | 0.00 | (159.64, 37.96) | (164.89, 37.96) | 5.25 | no |
| SLV-R1 | K | U116 | SOIC-14_3.9x8.7mm_P1.27mm | 0.00 | (158.3, 39.38) | (162.55, 46.741) | 8.50 | no |
| SLV-R1 | K | U213 | SOIC-14_3.9x8.7mm_P1.27mm | 2.95 | (164.7, 30.88) | (165.024, 29.673) | 1.25 | no |
| SLV-R1 | K | U215 | SOIC-14_3.9x8.7mm_P1.27mm | 1.40 | (153.9, 36.68) | - | none within 12 mm | no |
| SLV-L1 | P | C3307 | C0603 | 3.52 | (93.25, 280.475) | (98.446, 277.475) | 6.00 | no |
| SLV-L2 | EL | D4225 | SOD-123 | 0.00 | (243.61, 231.25) | (243.61, 237.5) | 6.25 | no |
| SLV-L2 | EL | RB4221 | R0603 | 0.93 | (242.64, 228.16) | (242.64, 223.41) | 4.75 | no |
| SLV-L2 | EL | RB4222 | R0603 | 3.68 | (242.64, 225.41) | (242.423, 225.285) | 0.25 | no |
| SLV-L2 | P | C230 | C0603 | 3.70 | (249.3, 231.5) | (249.55, 231.5) | 0.25 | no |
| SLV-L2 | P | U208 | SOIC-14_3.9x8.7mm_P1.27mm | 0.00 | (243.75, 227.5) | - | the re-placement search of the room study at 25 mm (DS-74) | no |

**Access hole in EL at (244, 230), 7.0 mm (DS-76):** inside the 3.75 mm keep-out already applied to EL at SLV-L2 (centre offset 0.00 mm), so it displaces nothing further.

## Region scans: 5 of 16 compared figures equal the authority's scratch runs; the differences are listed

Integer nodes of a 1 mm grid; a node is clear when it faces the named board, passes the edge, tab, adapter, selector and sub-toggle screens and has no locked hardware or fixed hole in its keep-out. Free positions are searched with the posts and the node as the only fixings. The node lists are in `region_scans`. A row named "y 22 to 69" or "y 176 to 291" counts the region without its last row, for comparison only.

| Figure | This study | Authority (scratch run) | Comparison |
| --- | --- | --- | --- |
| JL clear nodes (y 22 to 70) | 92 | 322 | differs |
| JL clear nodes, y 22 to 69 | 92 | 322 | differs |
| JL nodes with a free position for every part | 0 | 125 | differs |
| JL columns of those nodes | [] | [23.0, 40.0, 57.0, 74.0, 91.0] | differs |
| JR clear nodes | 176 | 176 | same |
| JR nodes with a free position for every part | 31 | 2 | differs |
| JR those nodes | None | [[244.0, 24.0], [244.0, 25.0]] | differs |
| Upper middle clear nodes (x 120 to 200) | 92 | 92 | same |
| Upper middle nodes with no integrated circuit lacking a free position | 21 | 0 | differs |
| Upper middle nodes with a free position for every part | 4 | 0 | differs |
| Lower right clear nodes | 25 | 20 | differs |
| Lower right clear nodes, y 176 to 291 | 25 | 20 | differs |
| Lower right y range | [226.0, 230.0] | [226.0, 230.0] | same |
| Lower right SOIC-14 without a free position per node | [1, 2] | [1, 4] | differs |
| Lower right clear nodes 70 mm or more from every post | 5 | - | not stated by the authority |
| Corner (7.5, 23.5): panel-side courtyard, mm | [2.25] | [2.25] | same |
| Corner (310.5, 23.5): panel-side courtyard, mm | [2.25] | [2.25] | same |

## Distance screen (DS-72, no rule): farthest point 88.44 mm above the post rows and 93.61 mm below; 0 and 55 nodes beyond 90 mm

| Region | Farthest node | mm | Nodes beyond the screen | Manager's count |
| --- | --- | --- | --- | --- |
| above the post rows (y <= 160) | (314, 79) | 88.44 | 0 | 95.71 mm at (160, 70), 165 nodes |
| below the post rows (y >= 175) | (4, 247) | 93.61 | 55 | 93.61 mm at (4, 247), 55 nodes |

| Region of K (x0, y0, x1, y1) | Side | Nodes | Farthest node | mm |
| --- | --- | --- | --- | --- |
| (4, 243, 8, 262) | below | 52 | (4, 247) | 93.61 |
| (4, 290, 4, 292) | below | 3 | (4, 292) | 90.43 |

| Sleeve | Nearest post, mm | Manager |
| --- | --- | --- |
| SLV-R1 | 126.65 | - |
| SLV-U2 | 136.00 | 136.00 |
| SLV-L1 | 101.15 | 101.15 |
| SLV-L2 | 70.00 | 70.00 |

The movement limit of DS-72 is ST-03's figure: NOT RUN on this list until ST-03 attempt a6 reports.

## Screw: M3 x 25 (ASSUMED) passes the head test and leaves the thread 2.80 and 4.80 mm behind K's rear face, against a 5.00 mm envelope

| Class | Grip, mm | Thread behind K, mm | Inside the envelope | Grip source |
| --- | --- | --- | --- | --- |
| long sleeve, JL or JR to K | 22.20 | 2.80 | yes | stack-candidate.json planes: JL face z -10.0 to K rear z -32.2 |
| short sleeve, P to K | 20.20 | 4.80 | yes | stack-candidate.json planes: P face z -12.0 to K rear z -32.2 |

Head at most 5.5 mm, not countersunk, against the 3.0 mm head radius of the panel-side test. Nut height and washer thickness: UNSOURCED, UNSOURCED.

## Interface: `fixings` keeps its keys; 34 entries, 22 active

Keys with unchanged meaning: `id`, `kind`, `xy`, `front_xy`, `front_board`, `boards`, `gap_mm`, `keepout_radius_mm`, `length_class`; added: `active`. The ruled sleeves keep the kind `sleeve added`. The reserve, the alternatives, the access hole and the scans are top-level objects and never in `fixings`.

| Fixing | Kind | Active | xy | Front board | Keep-out radius per board, mm |
| --- | --- | --- | --- | --- | --- |
| POWER-JL-+12V | post | yes | (40, 160) | JL | JL 3.75, K 4.05 |
| POWER-JL--12V | post | yes | (57, 160) | JL | JL 3.75, K 4.05 |
| POWER-JL-+5V | post | yes | (74, 160) | JL | JL 3.75, K 4.05 |
| POWER-JL-AGND1 | post | yes | (91, 160) | JL | JL 3.75, K 4.05 |
| POWER-JL-AGND2 | post | yes | (108, 160) | JL | JL 3.75, K 4.05 |
| POWER-JL-AGND3 | post | yes | (125, 160) | JL | JL 3.75, K 4.05 |
| POWER-JR-+12V | post | yes | (193, 160) | JR | JR 3.75, K 4.05 |
| POWER-JR--12V | post | yes | (210, 160) | JR | JR 3.75, K 4.05 |
| POWER-JR-+5V | post | yes | (227.5, 160) | JR | JR 3.75, K 4.05 |
| POWER-JR-AGND1 | post | yes | (244.5, 160) | JR | JR 3.75, K 4.05 |
| POWER-JR-AGND2 | post | yes | (261.5, 160) | JR | JR 3.75, K 4.05 |
| POWER-JR-AGND3 | post | yes | (278.5, 160) | JR | JR 3.75, K 4.05 |
| POWER-P-+12V | post | yes | (142, 175) | P | K 4.05, P 3.75 |
| POWER-P--12V | post | yes | (159, 175) | P | K 4.05, P 3.75 |
| POWER-P-+5V | post | yes | (176, 175) | P | K 4.05, P 3.75 |
| POWER-P-AGND1 | post | yes | (193, 175) | P | K 4.05, P 3.75 |
| POWER-P-AGND2 | post | yes | (98.5, 175) | P | K 4.05, P 3.75 |
| POWER-P-AGND3 | post | yes | (110, 175) | P | K 4.05, P 3.75 |
| SLV-R1 | sleeve added | yes | (159, 38) | JL | JL 3.75, K 4.05 |
| SLV-U2 | sleeve added | yes | (244, 24) | JR | JR 3.75, K 4.05 |
| SLV-L1 | sleeve added | yes | (93, 276) | P | K 4.05, P 3.75 |
| SLV-L2 | sleeve added | yes | (244, 230) | P | EL 3.75, K 4.05, P 3.75 |
| JL-SUP-1 | sleeve dropped | no | (6.5, 22.5) | JL | JL 3.75, K 4.05 |
| JL-SUP-2 | sleeve dropped | no | (6.5, 80) | JL | JL 3.75, K 4.05 |
| JL-SUP-3 | sleeve dropped | no | (6.5, 138) | JL | JL 3.75, K 4.05 |
| JR-SUP-1 | sleeve dropped | no | (311.5, 22.5) | JR | JR 3.75, K 4.05 |
| JR-SUP-2 | sleeve dropped | no | (311.5, 80) | JR | JR 3.75, K 4.05 |
| JR-SUP-3 | sleeve dropped | no | (311.5, 138) | JR | JR 3.75, K 4.05 |
| K-SUP-3 | sleeve dropped | no | (6.5, 160) | JL | JL 3.75, K 4.05 |
| K-SUP-4 | sleeve dropped | no | (311.5, 160) | JR | JR 3.75, K 4.05 |
| K-SUP-5 | sleeve dropped | no | (6.5, 243) | P | K 4.05, P 3.75 |
| K-SUP-6 | sleeve dropped | no | (311.5, 243) | P | EL 3.75, K 4.05, P 3.75 |
| K-SUP-7 | sleeve dropped | no | (6.5, 289.5) | P | K 4.05, P 3.75 |
| K-SUP-8 | sleeve dropped | no | (255.5, 289.5) | P | K 4.05, P 3.75 |

## Pins: 13 whole files, 11 objects, 10 decision rows and 1 review section

| Pin | SHA256 |
| --- | --- |
| DS-43 | c80de3cd9eb4b7fc229afec63ae4231fe2b28f5f3498641cb2767391fdd77ef3 |
| DS-44 | ea630dc80b607567f2020941de9bc03f38d471505c719d811c89fc85899e1c15 |
| DS-45 | fd063ea96d2f78041e8cead343adfcc862e086a8426aee3deed3605f4c01636f |
| DS-66 | 9d76e54171c64b1c17b8df322e26365e5bf8c3ffec7848f22da0daa588ca2723 |
| DS-70 | 4ca08935586381a803900307198d073b47550bb676f32fd7ff2bcf26c1155b57 |
| DS-72 | db81e22c17374cd4f38b6a515effb607d1959d9b14e69ead15faafd0b016f591 |
| DS-73 | 92631aaa732abfad66d965c0189c0852dbce1df5055c194c2493f36672ae8152 |
| DS-74 | ac65213d0b8dcdbed6ab6d3288c29a87548031cb329d0f9a4031f276789eaabb |
| DS-75 | cb907b51004015a5848b7cd3a4e6ea7cd256eb616fde38bef4a7c6a18834b107 |
| DS-76 | 02801200abda6e3e03fe76e8173b1c5a7f1591b3a6faeeb994d642bf0fb6ea8a |
| da-03 c2: scratch runs and H1 to H5 | c3cd4bea7a86ac24591197fef5a5c7a0dd0edbfcaac2094c290dfe9fafcb98c4 |
| design/stack/geometry/links/link-options.json fixing_keepout_radius_mm, board_edge_margin_mm | e0e744f7e8e9844fe473c8da173cc8e8d2dc22e1fecf958cfb9eba2d8dafae3f |
| design/stack/geometry/stack-candidate.json candidate.fixings (kept supports) | a795d3555182f7c54c4d7cb4eab5252839341a4a1a4d14b1b47ca6911779eeba |
| design/stack/geometry/stack-candidate.json candidate.pairs[].sites.*.replaces | 6c9018884dea7778293c5ae90a0366c31805b7e07ea541b3a6e0a58afeffae79 |
| design/stack/geometry/stack-candidate.json candidate.planes | f0e8e254bd96756af6d7bfd16be12395057144d30b808e910151425c2e4ff52c |
| design/stack/geometry/stack-candidate.json candidate.retired (K_headers, front_headers) | 9e1f2758fa7fe73aca0b1925b8d9446386aa69ffb465750c1f3382c06e8ac898 |
| design/stack/geometry/stack-candidate.json candidate.selectors_kept | 8b06d74ed309428d9ccd16570c6bb198c24b2fa540aa57f418e1d5d3995340b0 |
| design/stack/geometry/stack-candidate.json candidate.stack (K_rear_z_mm, K_rear_parts_z_mm) | d4e9d88a0e832b1e80a1e0c1de5a1f475626e3c29fe7bfcb33a88203ce6bda16 |
| design/stack/geometry/stack-candidate.json candidate.sub_toggles | 6a4bc1070b774ce2b342e1e0ace16cd1aab0c416b8fe122be666a137d25302ff |
| design/stack/geometry/stack-candidate.json candidate.tabs | 05c7f0282fafeddb9c658e463d780d229829827058ef5172951eb79cc034dd36 |
| design/stack/power-posts/joint-design.json joints | df388ed0273512f8103b98a1275de62e6ec7e0429a645d65edf518afb255ed46 |
| design/stack/spacers/spacer-set.json sleeve, length_allowance_mm, members | fed1446f89d2345d2692e822ac0e91b228c124d880bada37fdeb3c7f9bf4c436 |
| boards/osc-control/osc-control-layout.kicad_pcb | bd4530a78f5b6ca0e66236b9e0cabacd336abedacffc917c337af6f846d0474d |
| boards/osc-core/osc-core.kicad_pcb | 1f084c1cbf893d56fc79e9fe3b887b0610278ba32954b5a35343ce77af0f347e |
| boards/osc-jack-left/osc-jack-left.kicad_pcb | 4c04820e2688bff1a583a829425d84891273cb3486041d729f898d31fbdac113 |
| boards/osc-jack-right/osc-jack-right.kicad_pcb | 40c2150cec98b0d0ca9ef68e21ed2c6a1d43ff52f61101698cca67e6101061f6 |
| boards/osc-stage-optical/osc-stage-optical.kicad_pcb | 5c5f08fcb667f94b3b5412aa319be5f8d07786bfc232b4d8bceaf2b1715b8e81 |
| design/grid/placements.lock.json | 297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8 |
| design/partition/partition.json | 58ea1afde08c4f8dc1e2ec8cbd893bceb2981d7d9c312beb93daa59e1ba703c0 |
| design/stack/fixings/ruled-list.json | da568c75f49374163eeb9d7cc1c2d2c8fea633627942d901e9e28274ca4c7c1f |
| scripts/stack/fixings/fixings.py | 842955299e81a3d55fb0116e361e20c469ae37d7293fa197b4249efa55b84cea |
| scripts/stack/fixings/fixings_check.py | 02d565882c7211f2eebc1d36ef33d66922a04952382e30dac91d9616e46e76e7 |
| scripts/stack/fixings/fixings_readme.py | f0e5a3a8452a51303192392a3022c93655fa9d5447e6e169deb3b3e78ae4ea62 |
| scripts/stack/geometry/kicad_extract.py | 23093e93bf8a5c9072310531d771f9592783673c13f9a23dd70eb9272505ecdd |
| scripts/stack/geometry/stackgeom.py | b580e35aa4a25ce18dc84d7f9f199eb48e529d2c7775b162c07d5ae52cabe4f1 |

## NOT RUN: K's movement and strain on this list, native KiCad checks, any fit, strength or creep figure

- The movement limit of DS-72 on this list: ST-03 attempt a6.
- Copper clearance, DRC and routing around the holes: no KiCad was run; the screen is courtyard level.
- The flat links are not on the boards; ST-02 attempt a8 reads `fixings` as its keep-out list.
- UNSOURCED: nut height, washer thickness, creep of the printed sleeve. ASSUMED: the screw figure, the sleeve keep-out radii equal to the post radii, ceramic identity from the footprint class.
