# JR pilot 6 (brief Revision 1, DS-317): 8L left 293 open edges after class 9 and 286 after the swap pass (pilot 5 8L: 304); the board is not finished

This is an unvalidated draft study of the JR board (`mnta-osc-jack-right`) on the eight-layer scratch copy only. It follows `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot6-finishing-brief-20261202.md` Revision 1 (handed over at 3f96fc51, start commit 39b23683, pilot 5 input d583550e). It repeats pilot 5's 8L run with two additions: the board's 44 neck-down rule areas are kept and used (Default-class track 0.15 mm wide and 0.15 mm from other Default copper inside them), and a swap pass after class 9 that keeps a swap only when both connections complete. Nothing here is adopted, validated or ready for fabrication. Every limit the brief marks ASSUMED stays ASSUMED. No part moved, no via size changed and the rule file is byte-equal; the placement lock is byte-equal. `scripts/pcbgen/` was not edited and no router copy was needed. Only the study router was used; Freerouting was not.

Record fixes from the result review (reviews/mc04-jr-pilot6-result-review-20261204.md, 778e1679, findings 1 to 6; finding 7 is ruled in DS-320 and DS-321) were made by hand in this README and in result.json (`record_fixes`). No board, script or durable file changed. `readme.py` and `s3_result.py` do not carry them, so running either again would drop them.

Commits by the manager outside the study, none a pilot 6 change: 7e830f7f (records DS-319, the eight-layer definitions checkpoint (decisions.md, one line)); 39b23683 (records DS-318 and the eight-layer definitions brief (decisions.md and the campaign folder); made after the hand-over at 3f96fc51 and before this study started; the start commit).

`result.json` holds every acceptance row and the comparison table. `route-8l.json` gives the figures per class, `fanout-8l.json` every class 6 pin (with the neck-down stubs), `swaps.json` the swap pass (every edge, trial and kept swap), `open-edges-after-9.json` and `open-edges-final.json` sort every open edge, and `copper-use-after-9.json` and `copper-use.json` give copper use per 5 mm cell. Pictures per copper layer are in `pictures/after9/` and `pictures/final/`. Large records, boards and logs are in `/mnt/project-files/osc-fh12-variant/jr-pilot6/`, listed by hash in `durable-files.sha256`.

| Row | Status |
| --- | --- |
| Inputs | PASS |
| Scripts | RECORDED |
| Placement | PASS |
| Preparation | PASS |
| Classes 1 to 5 | PASS |
| Neck-down | PASS |
| Classes 6 to 9 | GATES PASS; classes incomplete (a result): 6, 7, 8, 9 |
| Swap pass | PASS |
| Completion | after class 9: OPEN (a result) / final (after the swap pass): OPEN (a result) |
| -12V and planes | PASS |
| DRC new copper | PASS |
| Parity | PASS |
| Comparison | RECORDED |
| Reproducibility | PASS |
| Requests | RECORDED |
| Exit | PASS |
| Durable copy | RECORDED |

## Neck-down sited 5 pins and completed 9 connections in classes 7 and 9

| Under the term | Tried | Completed | Length at 0.15 mm |
| --- | ---: | ---: | ---: |
| class 6 signal pins in an area with no class-width site | 147 | 5 | 9.6677 mm |
| class 7 failed connections | 60 | 0 | 0 mm |
| class 9 failed connections | 299 | 9 | 132.5 mm |
| swap pass (edge or rejoin under the term) | | 9 | 216.8 mm |

Class 6 stubs: D1508.2, D1103.1, D1104.2, D1105.2, D1207.2. Each of the 44 areas lies on all four of F.Cu, In2.Cu, In3.Cu and B.Cu. Merged per layer, they form 24 polygons on each of those layers (`areas_by_layer` in the class 6 record counts these merged polygons, not areas). None is on In6.Cu, so a router path narrowed on In6.Cu is refused by the exact check and its connection stays open. The router narrows only where its raster cell lies in the area mask eroded by one cell. DS-320 and DS-321 send the In6.Cu neck-down areas and the neck-down source lists to the routing work; nothing changes here.

- after class 9: 0 segments under 0.15 mm, 0 under 0.20 mm outside an area; the 561 narrow Rails/Ground segments (under class width) are identical as a set (net, layer, ends, width) to those of pilot 5's final 8L board (`jr-pilot5/8l/stage2/board-stage2.kicad_pcb`, checked against its hash list): 0 added, 0 removed; 142.2 mm of track at 0.15 mm.
- final: 0 segments under 0.15 mm, 0 under 0.20 mm outside an area; the 561 narrow Rails/Ground segments are identical as a set to pilot 5's final 8L board: 0 added, 0 removed; 232.6 mm of track at 0.15 mm.

## The swap pass gained 7 connections on the refilled basis (6 signal, 1 AGND); 82 of its 89 kept swaps closed edges already joined through a plane

On the refilled basis of the Completion row, open edges went from 293 after class 9 to 286 final. The 7 connections gained are 6 signal edges and 1 AGND edge (the refilled AGND count fell from 9 to 8). The pass queued its edges on the dump's native islands, which do not count a plane join (s2b_swap.py, the minimum spanning tree over `dump['islands']`). The brief counts open edges on the refilled basis everywhere else.

- **Kept swaps by edge net:** AGND 35, −12V 26, +12V 22, signal 6. The refilled list after class 9 holds 0 +12V edges and 1 −12V edge, so 82 of the 89 kept swaps closed no refilled open edge.
- **Cost of those 82 swaps:**
  - 817 mm of Rails/Ground copper and 41 vias on the 83 Rails/Ground edges, all at class width;
  - on the same swaps, the lifted Default connections net +77.5 mm and +10 vias (42 came back longer).
- **What was lifted:** every lifted connection is a class 7 (26) or class 9 (63) Default-net connection; no Rails/Ground copper was lifted.
- **Tries spent and edges left untried:**
  - Rails/Ground edges took 424 of the 903 edges tried.
  - The pass-2 queue held 446 edges (pass 1's 528 less its 82 kept swaps). The safety stop came at the 375th of them, partway through its candidates, leaving 71 untried.
  - The review counts 64 of 439 untried; 439 is the pass's own count after pass 2, not at its start.
- **Proposal for any rerun, from the review:** take the swap queue from the refilled open edges. The decision belongs to the design authority.


Liftable: 571 class 7 and 9 connections on Default nets ({"7": 122, "9": 449}). Passes: {"1": {"swaps_kept": 82}, "2": {"swaps_kept": 7}}. Process time 14,404.1 s; safety stop reached at trial 5087. Edges by result: {"no swap kept": 813, "safety stop": 1, "swap kept": 89}.

On the native-island basis, open edges went from 528 to 439 by the pass's own bookkeeping, and to 442 on the applied board (`open-edges-swap-check.json`, and 442 native open edges as saved). The 3-edge gap is all AGND: on the saved board AGND has 99 tree edges against the 96 expected (131 less 35 kept). At three kept AGND swaps, the pass merged the edge's two islands with the new copper without recomputing them (s2b_swap.py:310, `ga + gb + edge_cu`), and those joins do not hold on the applied board. Neither figure is the refilled count, which the gap does not affect.

Of the kept swaps, 83 completed a Rails/Ground edge and 6 a signal edge (edges tried: {"rails/ground": 424, "signal": 479}). In 19 kept swaps the lifted connection came back with the same length, vias and segments: the pass tries an edge only with a candidate lifted, as the brief sets it, so in those the lift was not what made room. These 19 gained nothing: all are Rails/Ground edges (AGND 10, −12V 6, +12V 3, all routed as links) in the plane-joined group above. A Rails/Ground edge counted open on the dump's islands may already be joined through its plane once the zones are refilled; that is why the refilled count (Completion row) moved less than the pass's own count.

| Edge net | Edge length mm | New length mm / vias | Lifted connection | Old length mm / vias | New length mm / vias |
| --- | ---: | ---: | --- | ---: | ---: |
| AGND | 0.1001 | 0.4 / 0 | class 9 #147 XC4C6D38EA76B57744A16 | 20.2066 / 0 | 20.2066 / 0 |
| AGND | 0.1521 | 3.7456 / 1 | class 9 #147 XC4C6D38EA76B57744A16 | 20.2066 / 0 | 20.7581 / 0 |
| AGND | 0.4589 | 0.4 / 0 | class 9 #28 X803124B7903DF9FB7714 | 15.5882 / 1 | 15.5882 / 1 |
| AGND | 0.6127 | 2.2657 / 1 | class 9 #386 XCC96E2237DD9C3D024A0 | 10.9882 / 1 | 10.9196 / 0 |
| AGND | 0.65 | 0.4 / 0 | class 9 #285 XE4A9F1815E7D24945069 | 27.3149 / 2 | 27.3149 / 2 |
| AGND | 0.7246 | 0.6657 / 1 | class 9 #166 XD530EC22A6F9A77BF12E | 54.9014 / 4 | 55.4872 / 4 |
| AGND | 0.8626 | 0.4 / 0 | class 9 #242 X36ED290BA489A02ADA82 | 23.048 / 1 | 23.048 / 1 |
| AGND | 0.875 | 2.6899 / 1 | class 7 #67 X058BE71DAF00A5A01CA2 | 39.8735 / 1 | 40.4593 / 1 |
| AGND | 0.974 | 0.3 / 0 | class 9 #526 XF05CCC36B39527DEEB24 | 31.6066 / 2 | 31.6066 / 2 |
| AGND | 1.0636 | 0.5 / 0 | class 9 #344 X63FA4E40E8472F0F1809 | 57.0534 / 4 | 57.2291 / 4 |
| AGND | 1.1691 | 0.4 / 0 | class 9 #14 X453F01FDA1D095440860 | 12.3953 / 0 | 12.3953 / 0 |
| AGND | 1.5948 | 1.3728 / 0 | class 9 #149 XFB50BB75A736A7613627 | 22.1037 / 1 | 22.1037 / 1 |
| AGND | 1.7392 | 3.5971 / 1 | class 7 #66 X34E6E1A14D764B3D5363 | 37.748 / 0 | 38.8078 / 3 |
| AGND | 1.7912 | 0 / 0 | class 9 #386 XCC96E2237DD9C3D024A0 | 10.9196 / 0 | 10.9196 / 0 |
| AGND | 1.7912 | 0.4 / 0 | class 7 #42 XCD1B35E26F74529DDE12 | 20.1681 / 1 | 17.6355 / 1 |
| AGND | 1.9212 | 2.0728 / 0 | class 9 #658 X88E9EA599D978373192A | 15.7326 / 2 | 15.5255 / 1 |
| AGND | 1.9276 | 0.4 / 0 | class 9 #385 X9C992B98CB8166B936E6 | 8.1355 / 2 | 8.1355 / 2 |
| AGND | 2.48 | 3.9456 / 0 | class 9 #283 X8108503B645F8B4BCFCC | 23.0894 / 2 | 23.0894 / 2 |
| AGND | 2.7828 | 8.1012 / 0 | class 9 #586 XCB21A3213E45AB3A3136 | 26.3836 / 1 | 26.3836 / 1 |
| AGND | 2.8657 | 3.2828 / 0 | class 7 #136 XD61AA59B6F4656314313 | 100.8 / 7 | 110.9 / 8 |
| +12V | 3.1005 | 4.1113 / 0 | class 9 #642 X7869E410BCFBF31274F7 | 22.2581 / 2 | 26.735 / 2 |
| AGND | 3.18 | 6.0142 / 0 | class 9 #57 XA0DEA185C6C238DDA7F2 | 21.4539 / 1 | 15.6924 / 1 |
| AGND | 3.1821 | 0.1 / 0 | class 9 #586 XCB21A3213E45AB3A3136 | 26.3836 / 1 | 26.3836 / 1 |
| +12V | 3.2337 | 6.6527 / 0 | class 9 #453 X9581C63B8433554E321A | 50.5948 / 1 | 51.009 / 1 |
| +12V | 3.264 | 4.8841 / 0 | class 9 #633 X31F7F761A6E29A17CBE3 | 34.9752 / 1 | 39.1953 / 1 |
| -12V | 3.356 | 28.0681 / 3 | class 7 #156 XC89A7749C254CCD82B34 | 138.5 / 5 | 139.4 / 5 |
| AGND | 3.437 | 5.1243 / 0 | class 9 #506 X42D1CD4265A522D2E178 | 26.6522 / 1 | 26.6522 / 2 |
| AGND | 3.4635 | 8.0527 / 1 | class 9 #664 X7869E410BCFBF31274F7 | 48.7345 / 2 | 48.7345 / 2 |
| AGND | 3.5918 | 12.7669 / 1 | class 9 #573 X48FC475AAE14A24EF72C | 29.2581 / 3 | 28.8811 / 3 |
| -12V | 3.6119 | 4.8042 / 0 | class 7 #74 XD2CD8F2DD019093785A4 | 41.8215 / 2 | 41.9973 / 2 |
| AGND | 3.79 | 0.3828 / 1 | class 9 #148 XA722A4EC7F452FB17AC1 | 17.1752 / 0 | 17.761 / 0 |
| -12V | 3.8251 | 5.0899 / 0 | class 7 #89 XF8917A8C5EEFE26E670F | 63.26 / 0 | 73.4191 / 3 |
| +12V | 3.9019 | 4.4627 / 0 | class 7 #125 X3C092ED557D16F7678FC | 90.5477 / 5 | 91.6021 / 5 |
| AGND | 4.0307 | 2.9042 / 0 | class 9 #208 X32E6DB100FA02FFB3E61 | 40.925 / 5 | 41.0421 / 5 |
| +12V | 4.1376 | 22.8238 / 1 | class 9 #54 X1A2275C0E74AF26829AC | 17.7522 / 2 | 18.1664 / 2 |
| AGND | 4.272 | 7.5426 / 0 | class 9 #648 X8E74923CCE2319FBD17C | 14.7569 / 2 | 14.7912 / 2 |
| AGND | 4.2873 | 4.7142 / 0 | class 9 #427 X37A5F99EDA77927A3AB2 | 11.4243 / 0 | 13.9083 / 0 |
| AGND | 4.3328 | 11.0527 / 0 | class 7 #148 X7233565AE71A94755195 | 116.2 / 6 | 118.1 / 7 |
| -12V | 4.415 | 15.6439 / 0 | class 9 #43 X2168CC7CD76C7EE2C74D | 47.3316 / 2 | 45.6789 / 5 |
| -12V | 4.4174 | 10.4569 / 1 | class 9 #270 XD2F0FF4101421C14744E | 33.0806 / 3 | 33.8421 / 3 |
| AGND | 4.6943 | 12.4569 / 0 | class 9 #81 X6F5A5A8A7F9704DECD3D | 36.8718 / 3 | 36.9304 / 3 |
| +12V | 4.7605 | 5.6255 / 0 | class 7 #143 XB94B6FA28DE6E550608C | 121.7 / 4 | 131.2 / 4 |
| -12V | 4.921 | 7.274 / 0 | class 9 #664 X7869E410BCFBF31274F7 | 48.7345 / 2 | 50.1286 / 2 |
| -12V | 4.925 | 7.8083 / 0 | class 7 #128 XA504C9B1F853C30BEAC2 | 99.5259 / 3 | 100.2 / 3 |
| -12V | 4.9454 | 0 / 0 | class 7 #91 X10852B4E217E1D395843 | 78.2931 / 1 | 78.2931 / 1 |
| AGND | 5.1317 | 8.4569 / 0 | class 9 #219 X3B5049AB62B0895D656C | 5.2142 / 0 | 2.7314 / 0 |
| -12V | 5.1919 | 7.3912 / 0 | class 9 #532 X4BF78DA3D5FDD7481F11 | 31.6137 / 3 | 31.6137 / 3 |
| XCE091C6E3F2AE27456C4 | 5.4052 | 14.3497 / 1 | class 7 #87 XF19CF8B5CE37D561D88A | 58.7262 / 1 | 61.5061 / 1 |
| AGND | 5.7866 | 7.477 / 0 | class 9 #75 XD340BEEC39BB11B085BC | 25.6693 / 2 | 25.6693 / 1 |
| -12V | 6.0342 | 9.1071 / 0 | class 7 #42 XCD1B35E26F74529DDE12 | 17.6355 / 1 | 17.6355 / 1 |
| +12V | 6.1814 | 6.687 / 1 | class 9 #532 X4BF78DA3D5FDD7481F11 | 31.6137 / 3 | 31.6137 / 3 |
| AGND | 6.2086 | 6.9497 / 0 | class 9 #642 X7869E410BCFBF31274F7 | 26.735 / 2 | 26.4865 / 1 |
| -12V | 6.25 | 67.5492 / 2 | class 7 #77 XCD1B35E26F74529DDE12 | 63.7286 / 0 | 63.8458 / 0 |
| +12V | 6.395 | 5.377 / 0 | class 7 #97 X15A31970A06D461453EF | 71.0708 / 1 | 72.3838 / 1 |
| -12V | 6.5368 | 8.5841 / 0 | class 9 #186 X1B1E576DA5F6E4F74650 | 18.2167 / 2 | 18.2167 / 2 |
| -12V | 6.6515 | 24.1811 / 1 | class 9 #243 X028C2BA905DDCA5D2ADB | 24.9782 / 2 | 25.1439 / 2 |
| -12V | 6.6967 | 5.877 / 0 | class 7 #127 XC504154F084880E31BD0 | 97.4595 / 4 | 97.5767 / 4 |
| -12V | 6.7115 | 3.4456 / 0 | class 9 #518 XE77F5723F212D8B61446 | 11.9882 / 1 | 11.9882 / 1 |
| +12V | 6.8 | 9.2841 / 0 | class 9 #317 X593156CEB5FC768C07CB | 9.2941 / 0 | 9.4669 / 0 |
| -12V | 7.1243 | 9.077 / 0 | class 7 #59 XC0EE167C419B9155F9DB | 33.374 / 0 | 33.374 / 0 |
| -12V | 7.4777 | 16.5439 / 0 | class 9 #121 X7C2AFD7569FC3F7665B1 | 23.148 / 0 | 27.251 / 1 |
| -12V | 7.5348 | 18.3953 / 1 | class 9 #439 X1BE4D8937F1ECC8B3663 | 28.2024 / 1 | 29.8267 / 0 |
| -12V | 7.6374 | 10.3598 / 1 | class 9 #282 X6E16B2A71F92AC90B9FB | 19.4907 / 2 | 31.2664 / 3 |
| +12V | 8.1006 | 10.6024 / 1 | class 9 #413 XF9E3A78E431C36A0163B | 100.9 / 7 | 101.0 / 7 |
| +12V | 8.2849 | 19.1054 / 1 | class 9 #335 XC7DB95396C903C8D8214 | 34.7149 / 1 | 34.7149 / 1 |
| -12V | 8.3662 | 11.2841 / 1 | class 9 #522 X31C0C9AFC4A94317FFF8 | 16.5924 / 0 | 16.5924 / 0 |
| -12V | 8.9526 | 9.5154 / 1 | class 9 #661 XAAB82EC8CB3015741D7F | 22.9581 / 2 | 27.0622 / 2 |
| X2F5B823306974898D9F6 | 9.6276 | 21.4066 / 2 | class 7 #65 XB66E196D7399A865DFDB | 36.9789 / 0 | 36.8836 / 4 |
| -12V | 9.6336 | 26.4154 / 2 | class 7 #70 XC960027B02DECF254F85 | 40.3966 / 2 | 40.3966 / 2 |
| +12V | 9.6715 | 16.4598 / 1 | class 9 #645 XAAB82EC8CB3015741D7F | 9.774 / 0 | 9.5225 / 0 |
| -12V | 9.9746 | 12.1669 / 1 | class 9 #109 XF20EBAE4CA8B569A1B68 | 14.7598 / 0 | 15.3397 / 1 |
| -12V | 10.1641 | 23.3208 / 0 | class 9 #408 X2955D142B82831A55F6B | 51.4671 / 3 | 51.073 / 2 |
| +12V | 10.3098 | 33.9125 / 1 | class 7 #148 X7233565AE71A94755195 | 118.1 / 7 | 118.1 / 7 |
| +12V | 10.3303 | 32.5007 / 1 | class 9 #43 X2168CC7CD76C7EE2C74D | 45.6789 / 5 | 45.6789 / 5 |
| +12V | 10.5671 | 20.748 / 1 | class 7 #109 X8B82B2EF48894A1D4808 | 86.0963 / 4 | 86.3306 / 4 |
| +12V | 10.7703 | 13.4723 / 2 | class 7 #112 X19EA6A994AC253A3351F | 97.2595 / 8 | 96.1825 / 5 |
| +12V | 11.2099 | 23.5936 / 2 | class 9 #30 XC842433CF2A2DFDA9DEA | 16.3426 / 0 | 26.4924 / 2 |
| +12V | 11.3485 | 12.761 / 1 | class 9 #332 X4562B01F6091DD71B345 | 17.764 / 0 | 17.764 / 0 |
| XC1B28A40D99EA41E0F58 | 22.1354 | 52.0257 / 5 | class 9 #654 XA32952F233C8BCB330E9 | 12.5569 / 1 | 13.7095 / 1 |
| X2F5B823306974898D9F6 | 27.8799 | 59.2889 / 5 | class 9 #575 X18CA79980F0772E24B14 | 27.4966 / 2 | 44.7161 / 2 |
| X43ED86A6B8C18B0E9FC5 | 28.9151 | 52.2019 / 5 | class 7 #116 XDC243BA4733C27D50F5F | 81.9683 / 4 | 81.9683 / 3 |
| XA5D3D741C49883F74C6B | 35.8245 | 41.5296 / 0 | class 9 #476 X2991A598B25CC1000259 | 31.1723 / 1 | 30.4735 / 0 |
| AGND | 0.97 | 0.5 / 0 | class 7 #111 X1D6CB2C11B96B64481EB | 87.3737 / 5 | 87.4323 / 5 |
| +12V | 3.2227 | 3.9042 / 0 | class 9 #77 X5EDF1F4CE328973511BF | 37.0647 / 2 | 37.299 / 2 |
| +12V | 4.5117 | 5.7527 / 0 | class 7 #128 XA504C9B1F853C30BEAC2 | 100.2 / 3 | 100.5 / 3 |
| +12V | 6.3063 | 8.4627 / 0 | class 9 #114 X44B39AF81AA91F12A5CB | 19.6841 / 1 | 20.0154 / 3 |
| -12V | 8.0623 | 12.887 / 0 | class 9 #430 X22C97783CE6739596681 | 17.7024 / 1 | 17.7024 / 1 |
| -12V | 8.3793 | 38.425 / 5 | class 9 #634 XD43673CC7E4EF6A3292D | 40.512 / 2 | 45.2936 / 2 |
| +12V | 8.7497 | 22.5581 / 1 | class 9 #30 XC842433CF2A2DFDA9DEA | 26.4924 / 2 | 26.4924 / 2 |

After the swap: DRC {"rule_errors": 0, "schematic_parity_issues": 0}; classes 1 to 6 and 8 unchanged: True; class 7 and 9 copper not lifted unchanged: True.

## Comparison: pilot 5 8L, pilot 6 after class 9, pilot 6 final

| Figure | Pilot 5 8L | Pilot 6 after 9 | Pilot 6 final |
| --- | ---: | ---: | ---: |
| open edges (refilled) | 304 | 293 | 286 |
| no via site | 184 | 177 | 176 |
| no channel | 120 | 116 | 110 |
| M2 nodes complete at the end (of 56) | 55 | 55 | 55 |
| link connections | 124 of 182 | 122 of 182 | 122 of 182 |
| class 6 sited | 1864 of 2128 | 1869 of 2128 | 1869 of 2128 |
| unsited pins (Ground / Rails / Signal) | 28 / 2 / 234 | 28 / 2 / 229 | 28 / 2 / 229 |
| vias | 3,167 | 3,196 | 3,267 |
| track length mm | 26,266.9 | 26,506.0 | 27,661.8 |
| length at 0.15 mm | 0 | 142.2 | 232.6 |
| open -12V edges | 1 | 1 | 1 |
| router process s | 5,875.1 | 6,313.1 | 20,717.2 |
| wall s | 7,928 | 8,278 | 23,125 |

Track length by layer and copper use per layer (peak and mean of the 5 mm cells) are in `result.json` (Comparison).

## DRC: 0 errors on both boards; capped counts (199 is a floor): silk_over_copper/warning, silk_overlap/warning, via_dangling/warning

Uncapped dangling vias (stage 3, native check): after class 9 290, final 290. The final board adds one `track_dangling` warning:

- the segment is bdd69443, 0.1 mm long on In6.Cu, net X7C2AFD7569FC3F7665B1;
- it belongs to class 9 connection #123 and was not lifted;
- it ended on the copper of the same net's class 9 connection #121, which the swap pass lifted and rerouted elsewhere, so its end now touches nothing. Unconnected items are capped in the DRC JSON; the complete count is the Completion row.

## Replays: class 6 byte-identical, swap pass byte-identical

Class 6 was run again from the board after class 5; its proposal, board after class 6 and join check are byte-identical. The swap pass was run again from the board after class 9 to the record run's trial count (its safety stop is a clock decision, so the replay applies none and ends at that count); its proposal and board after the swap are byte-identical, and its record equals the first apart from the fields named in result.json.

## 6 superseded or failed attempts, each with its cost

- First run of stages 0 and 1 (wrappers/run01.sh 39b23683): stage 0 passed; stage 1 stopped in s1_prep_edit.py, whose pilot 2 assertion required the neck-down areas to have been removed as text first. The assertion was changed to require the 44 areas to be present (they are kept in this pilot) and the step rerun from the start in the same folders, which the runner recreates (no partial output reused). Log overwritten by the rerun; no record kept. Cost: 34 s of wall time (heavy-guard).
- Second run of stages 0 and 1 (wrappers/run01.sh 39b23683): stages 0 and 1 passed and the 8L copy was made and checked; the s8_run.sh check then read the stage 1 open-edge count from prep.json, which pilot 5 wrote before the 8L copy and pilot 6 writes after it (its record compares the 8L copy too). s8_run.sh now reads it from stage1/ratsnest.json; the whole step was rerun, its runner recreating every folder. Cost: 58 s of wall time (heavy-guard).
- First sort of the board after class 9 (s3_sort.py inside wrappers/run3.sh after9): stage 3 itself passed (heavy-guard PASS, 285 s); the sort wrote open-edges-after-9.json, then stopped in its picture step with a NameError: the new stage 3 folder name was used in the picture label but not passed to the picture function. The name is now passed; the sort was rerun by hand with the same arguments (host python, no guard), rewriting open-edges-after-9.json and writing copper-use-after-9.json and the open-edge picture. Stage 3 was not rerun. Cost: about 4 s of process time for the failed sort; 4 s wall for the rerun.
- First swap pass (wrappers/swap.sh on .circuit-cache/jr-pilot6-8l), stopped by a container restart: started at 2026-12-03 00:15:28 UTC right after stage 3 of the board after class 9; the container restarted at about 00:23 UTC (uptime 0 min at 00:23:34), which stopped the run and dockerd. It had written only its header line (log swap.log, kept); no swap proposal, record, DRC or board was written, and the working board of that folder was only a copy of the board after class 9. dockerd was restarted by hand (the pinned KiCad image was still present). Kept from before the restart, each checked again: the class 1 to 9 outputs against stage2/files.sha256 (written when class 9 ended; heavy-guard PASS) with the board after class 9 equal to board-stage2.kicad_pcb, stage 3 of that board against stage3-after9/files.sha256 (heavy-guard PASS), and the class 6 replay (heavy-guard PASS). The swap pass was rerun from the board after class 9 in the fresh folder .circuit-cache/jr-pilot6-swap/ (wrappers/swap.sh now builds it after checking the hash list), log swap-2.log; the final stage 3 runs there. Cost: about 8 min of wall time (00:15:28 to the restart); process time not recorded.
- Waiting chain after the swap pass: final stage 3 and the swap replay, the first chained without the replay's trial count: the chain (swap pass, then run3.sh final, then repro.sh swap) was stopped by hand once the swap pass ended at its safety stop (trial 5087): a replay without the record run's trial count would stop on the clock at a different trial. Before the replay started, s2b_swap.py gained the replay path (MAX_TRIAL ends the pass at the recorded count and turns off the safety stop; the record run is unaffected) and repro.sh passes the count. No output of the chain was used. Cost: none beyond queue time (the replay had not started).
- Swap replay (wrappers/repro.sh swap, .circuit-cache/jr-pilot6-rswap) and final stage 3 (wrappers/run3.sh final), stopped by a second container stop: the replay held the heavy-guard slot from 2026-12-03 05:33 UTC and final stage 3 was queued behind it; the session then stopped on a usage limit and the container restarted (log writes end at 09:03 UTC on 2026-12-03; uptime 0 min at 2026-12-04 07:04 UTC). The replay had written no proposal, record or board; final stage 3 had not started (no stage3 folder). dockerd was restarted by hand. Kept, each checked again: the swap record run in .circuit-cache/jr-pilot6-swap/ against stage2/files-swap.sha256 (heavy-guard PASS, its DRC, keep and open-edge gates passed), and everything kept after the first restart. Both steps were rerun from their recorded inputs: final stage 3 recreates its output folder, and the replay folder is recreated by repro.sh. Cost: about 3.5 h of wall time of the replay (05:33 to about 09:03 UTC, process time not recorded); final stage 3 none.

## NOT RUN

- any electrical check: current in a 0.15 mm track, crosstalk, return paths, stability
- fabricator review of 0.15 mm track and gap at 2 oz copper (zero margin to the rule)
- a smaller signal via, a smaller annular ring, or a via in a signal pad
- part shifts; any placement change
- the eight-layer stackup itself: thicknesses, via aspect ratio, cost, supply at 2 oz; no quote requested
- the FH12 mask web and solder bridging
- Freerouting; finishing by finish_routes.py
- #59 output-protection geometry; qualified 'M1 by via' sites
- physical fit and any first article
- JL, K, P and EL routing

## What neck-down gained, what the swap pass gained, and what is still open

Neck-down sited 5 of 147 signal pins that lay in an area with no class-width site, and completed 0 of 60 failed class 7 connections and 9 of 299 failed class 9 connections when retried under the term; the final board carries 232.6 mm of track at 0.15 mm. After class 9 the board has 293 open edges against pilot 5's 304, a difference that also contains the knock-on of the class 6 stubs on the minimum spanning trees of classes 7 and 9. The swap pass kept 89 swaps before its safety stop. It gained 7 connections on the refilled basis (6 signal, 1 AGND). The other 82 added 817 mm of Rails/Ground copper and 41 vias on plane-joined edges, and the lifted Default connections grew by 77.5 mm and 10 vias. That leaves 286 open edges (176 with a bare pin, 110 with no channel). Still open: every edge in `open-edges-final.json`, the electrical and fabrication questions of 0.15 mm track at 2 oz, and every item under NOT RUN.
