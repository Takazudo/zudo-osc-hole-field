# JR hand-routing work list (DS-337)

Unvalidated draft desk list. Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-hand-worklist-brief-20261205.md`
Revision 1. It changes nothing and starts no hand routing. Built by `build.py` from existing records; no oracle, router or
heavy run.

## 282 open edges listed, 7 of them closed only by branch B's small via

`worklist.json` and `worklist.csv` carry one row per pilot 6b open edge (282), ordered by net and ends. Branch B's 275 is the second
column: 275 edges are still open there, and 7 are marked "closed in pilot 7 branch B with the small via only" (1 class 9 connection, 6 swaps). Every table sums to 282 and to 275 (checked).

## Table 1: envelope blocks hold the most edges (106); M4B is the densest instance (38)

Family totals at 6b: envelope 106, offset 87, mix4_vca 60, wavefolder 16, other 12, noise 1.

| Family | Instance | 6b total | no via site | no channel | B total | no via site | no channel |
|---|---|---|---|---|---|---|---|
| mix4_vca | M4B | 38 | 23 | 15 | 36 | 22 | 14 |
| envelope | E6 | 26 | 7 | 19 | 25 | 7 | 18 |
| mix4_vca | M4A | 22 | 14 | 8 | 21 | 13 | 8 |
| envelope | E5 | 19 | 8 | 11 | 19 | 8 | 11 |
| offset | A03 | 19 | 16 | 3 | 19 | 16 | 3 |
| offset | A04 | 19 | 17 | 2 | 19 | 17 | 2 |
| envelope | E4 | 18 | 15 | 3 | 17 | 15 | 2 |
| envelope | E2 | 16 | 14 | 2 | 16 | 14 | 2 |
| wavefolder | W1 | 16 | 10 | 6 | 15 | 10 | 5 |
| envelope | E1 | 14 | 9 | 5 | 14 | 9 | 5 |
| offset | A06 | 14 | 6 | 8 | 14 | 6 | 8 |
| envelope | E3 | 13 | 8 | 5 | 12 | 8 | 4 |
| offset | A02 | 12 | 8 | 4 | 12 | 8 | 4 |
| offset | A05 | 12 | 9 | 3 | 12 | 9 | 3 |
| other | no region | 12 | 0 | 12 | 12 | 0 | 12 |
| offset | A01 | 11 | 10 | 1 | 11 | 10 | 1 |
| noise | N1 | 1 | 1 | 0 | 1 | 1 | 0 |
| sum | | 282 | | | 275 | | |

## Table 2: the ten densest regions are M4B, E6, M4A, A03, A04, E5, E4, E2, W1, A06

Region is the pilot's recorded sort region (the net's instance, else the first pad end's instance).

| Region | 6b total | no via site | no channel | edges crossing regions | B total | no via site | no channel |
|---|---|---|---|---|---|---|---|
| M4B | 38 | 23 | 15 | 19 | 36 | 22 | 14 |
| E6 | 26 | 7 | 19 | 12 | 25 | 7 | 18 |
| M4A | 22 | 14 | 8 | 7 | 21 | 13 | 8 |
| A03 | 19 | 16 | 3 | 7 | 19 | 16 | 3 |
| A04 | 19 | 17 | 2 | 10 | 19 | 17 | 2 |
| E5 | 19 | 8 | 11 | 5 | 19 | 8 | 11 |
| E4 | 18 | 15 | 3 | 5 | 17 | 15 | 2 |
| E2 | 16 | 14 | 2 | 6 | 16 | 14 | 2 |
| W1 | 16 | 10 | 6 | 10 | 15 | 10 | 5 |
| A06 | 14 | 6 | 8 | 7 | 14 | 6 | 8 |
| E1 | 14 | 9 | 5 | 0 | 14 | 9 | 5 |
| E3 | 13 | 8 | 5 | 4 | 12 | 8 | 4 |
| A02 | 12 | 8 | 4 | 1 | 12 | 8 | 4 |
| A05 | 12 | 9 | 3 | 4 | 12 | 9 | 3 |
| A01 | 11 | 10 | 1 | 2 | 11 | 10 | 1 |
| no region | 11 | 0 | 11 | 11 | 11 | 0 | 11 |
| N1 | 1 | 1 | 0 | 1 | 1 | 1 | 0 |
| interfaces | 1 | 0 | 1 | 1 | 1 | 0 | 1 |
| sum | 282 | | | | 275 | | |

## Table 3: 268 of 282 edges are Default class

| Net class | Link or local | 6b | B |
|---|---|---|---|
| Default | link net | 49 | 49 |
| Default | local net | 219 | 212 |
| Rails | link net | 0 | 0 |
| Rails | local net | 6 | 6 |
| Ground | link net | 0 | 0 |
| Ground | local net | 8 | 8 |
| sum | | 282 | 275 |

## Table 4: 148 unsited pins at 6b, 146 in branch B, all blocked by via keep-out, pad or clearance

Blocker detail is pilot 6 class 6 fan-out cause record (main cause kind); pilot 6b and branch B ran no new fan-out for these pins except branch B's signal pins, whose reason is the same.

| Part type (reference prefix) | 6b | B |
|---|---|---|
| C | 4 | 4 |
| D | 25 | 25 |
| R | 10 | 10 |
| RB | 1 | 1 |
| TP | 1 | 1 |
| U | 107 | 105 |

| Main blocker (pilot 6 class 6 cause) | 6b | B |
|---|---|---|
| same-face pad (own part) | 90 | 89 |
| earlier copper | 44 | 43 |
| opposite-face pad | 10 | 10 |
| keep-out | 4 | 4 |

## Table 5: 182 of 282 edges span over 15 mm (177 of 275 in branch B)

| Straight-line distance | 6b | B |
|---|---|---|
| up to 2 mm | 6 | 6 |
| 2 to 5 mm | 21 | 21 |
| 5 to 15 mm | 73 | 71 |
| over 15 mm | 182 | 177 |
| sum | 282 | 275 |

## Table 6: 226 open nets at 6b, 221 in branch B

| Open edges on the net | 6b nets | B nets |
|---|---|---|
| 1 | 179 | 176 |
| 2 | 45 | 43 |
| 3 or more | 2 | 2 |

## Work packages: one per region, densest first

Hints are ASSUMED and come only from recorded reasons. No time estimate.

1. **M4B**: 38 edges (23 no via site, 15 no channel); 36 in branch B.
   - use a via in the pad or change layer under the part (14 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (7 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
2. **E6**: 26 edges (7 no via site, 19 no channel); 25 in branch B.
   - nudge the part on the other face or shift the via site (4 pins, recorded main cause opposite-face pad) - ASSUMED
   - use a via in the pad or change layer under the part (3 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
3. **M4A**: 22 edges (14 no via site, 8 no channel); 21 in branch B.
   - use a via in the pad or change layer under the part (8 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (6 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
4. **A03**: 19 edges (16 no via site, 3 no channel); 19 in branch B.
   - use a via in the pad or change layer under the part (12 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (5 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
5. **A04**: 19 edges (17 no via site, 2 no channel); 19 in branch B.
   - move an existing track aside to free a via site (12 pins, recorded main cause earlier copper) - ASSUMED
   - use a via in the pad or change layer under the part (3 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
6. **E5**: 19 edges (8 no via site, 11 no channel); 19 in branch B.
   - use a via in the pad or change layer under the part (6 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (2 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
7. **E4**: 18 edges (15 no via site, 3 no channel); 17 in branch B.
   - use a via in the pad or change layer under the part (12 pins, recorded main cause same-face pad) - ASSUMED
   - nudge the part on the other face or shift the via site (2 pins, recorded main cause opposite-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
8. **E2**: 16 edges (14 no via site, 2 no channel); 16 in branch B.
   - use a via in the pad or change layer under the part (14 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
9. **W1**: 16 edges (10 no via site, 6 no channel); 15 in branch B.
   - use a via in the pad or change layer under the part (6 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (3 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
10. **A06**: 14 edges (6 no via site, 8 no channel); 14 in branch B.
   - use a via in the pad or change layer under the part (7 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
11. **E1**: 14 edges (9 no via site, 5 no channel); 14 in branch B.
   - use a via in the pad or change layer under the part (5 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (2 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
12. **E3**: 13 edges (8 no via site, 5 no channel); 12 in branch B.
   - use a via in the pad or change layer under the part (8 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
13. **A02**: 12 edges (8 no via site, 4 no channel); 12 in branch B.
   - use a via in the pad or change layer under the part (5 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (3 pins, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
14. **A05**: 12 edges (9 no via site, 3 no channel); 12 in branch B.
   - use a via in the pad or change layer under the part (7 pins, recorded main cause same-face pad) - ASSUMED
   - move an existing track aside to free a via site (1 pin, recorded main cause earlier copper) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
15. **A01**: 11 edges (10 no via site, 1 no channel); 11 in branch B.
   - move an existing track aside to free a via site (8 pins, recorded main cause earlier copper) - ASSUMED
   - use a via in the pad or change layer under the part (3 pins, recorded main cause same-face pad) - ASSUMED
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
16. **no region**: 11 edges (0 no via site, 11 no channel); 11 in branch B.
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED
17. **N1**: 1 edge (1 no via site, 0 no channel); 1 in branch B.
   - use a via in the pad or change layer under the part (1 pin, recorded main cause same-face pad) - ASSUMED
18. **interfaces**: 1 edge (0 no via site, 1 no channel); 1 in branch B.
   - open a channel by moving existing tracks aside or changing layer along the run - ASSUMED

## 14 Rails and Ground edges and 49 link-net edges need care beyond one circuit

Rails and Ground:

- +5V: U7308.6 - U7307.6 (no via site, A03, 3.5001 mm)
- +5V: track end at (291.495, 147.000) - R5206.1 (no via site, W1, 7.0479 mm)
- +5V: track end at (318.200, 93.100) - R4114.1 (no via site, E1, 9.2347 mm)
- +5V: track end at (350.100, 179.500) - U7308.6 (no via site, A03, 8.4329 mm)
- +5V: track end at (382.700, 149.700) - track end at (392.745, 154.675) (no channel, no region, 11.2095 mm)
- -12V: track end at (405.950, 106.000) - D4603.1 (no via site, E6, 5.4913 mm)
- AGND: C7320.2 - track end at (360.000, 210.000) (no channel, A03, 9.1522 mm)
- AGND: C7420.2 - TP990023.1 (no via site, A04, 9.2284 mm)
- AGND: C7522.2 - C7521.2 (no via site, A05, 3.1484 mm)
- AGND: C7621.2 - U7606.10 (no via site, A06, 3.4105 mm)
- AGND: R7532.2 - C7523.2 (no channel, A05, 4.9523 mm)
- AGND: track end at (321.400, 189.000) - C7123.2 (no via site, A01, 0.3092 mm)
- AGND: track end at (343.100, 201.800) - TP990019.1 (no channel, interfaces, 8.2492 mm)
- AGND: track end at (396.900, 119.800) - C4516.2 (no via site, E5, 1.439 mm)

Link nets (FH12 link contacts):

- X010BBC55D32CBEB7B85A: track end at (299.350, 185.950) - U8417.10 (no via site, M4B, 79.7808 mm)
- X069AA41BCE4A36C26FB2: track end at (404.700, 91.230) - track end at (299.350, 188.950) (no channel, no region, 143.6935 mm)
- X159FBF6DE77D7E9413DA: U8418.3 - track end at (299.350, 181.950) (no via site, M4B, 67.4128 mm)
- X22673737DADEA6D168CE: J701701.35 - U8317.10 (no via site, M4A, 119.3943 mm)
- X2BA1EDE6C92351885A00: track end at (299.350, 183.950) - U8417.12 (no via site, M4B, 79.0837 mm)
- X2D597327EED2D1A7509E: track end at (408.480, 159.020) - J701601.7 (no channel, no region, 123.379 mm)
- X336C61AF6CF1D910255B: D1104.1 - track end at (373.850, 179.450) (no via site, M4A, 102.0682 mm)
- X346DD33A417B8C52D3FF: U4547.3 - track end at (299.350, 197.950) (no via site, E5, 125.7871 mm)
- X3D7CF082942698C676AF: D1105.2 - J701301.5 (no channel, M4A, 113.6348 mm)
- X3F3C53CC94BD95AE5C54: U4546.9 - track end at (299.350, 194.950) (no channel, E5, 113.8288 mm)
- X498DE6D8563260D00A21: U4247.12 - J701501.3 (no via site, E2, 36.2178 mm)
- X498DE6D8563260D00A21: U4247.12 - U4246.2 (no via site, E2, 11.3623 mm)
- X4B8C26BB8E9C320C2F28: R7125.1 - J701401.7 (no channel, A01, 110.8214 mm)
- X53912B1E6E7E640E4157: track end at (373.850, 178.450) - U8314.13 (no channel, M4A, 90.3566 mm)
- X71B9E05195347FA9C8C2: U4546.12 - track end at (299.350, 196.950) (no channel, E5, 112.8946 mm)
- X73B2519EBEC246C65607: U7309.5 - track end at (292.050, 92.650) (no via site, A03, 117.4603 mm)
- X73B2519EBEC246C65607: track end at (362.600, 198.200) - U7309.5 (no via site, A03, 10.0717 mm)
- X78BDC6ABACC4E8D7872D: J701601.5 - U4247.5 (no via site, E2, 50.5264 mm)
- X7A60CDBDD22898ADD05B: track end at (391.410, 116.370) - track end at (299.350, 195.950) (no channel, no region, 121.6882 mm)
- X7B545BC6CA49A1F0FF11: track end at (373.850, 180.450) - track end at (296.120, 102.040) (no channel, no region, 110.4087 mm)
- X862B85B7365A480D1EC4: U4447.3 - track end at (366.250, 129.750) (no via site, E4, 18.1859 mm)
- X8A939B676B6F87E5F9A3: U4346.12 - J701501.9 (no via site, E3, 35.6463 mm)
- X8C35A836AF988046FF6E: U7509.5 - J701301.25 (no via site, A05, 101.8851 mm)
- X8C35A836AF988046FF6E: track end at (396.600, 198.600) - U7509.5 (no via site, A05, 9.7812 mm)
- X9F61A7055EEEA35F62E7: U4646.12 - track end at (299.350, 189.950) (no via site, E6, 98.8367 mm)
- XA0019CBD381390FABFAF: U4547.10 - track end at (299.350, 191.950) (no channel, E5, 123.188 mm)
- XA485A04AF81D21F345C4: U4447.12 - U4446.2 (no via site, E4, 11.3623 mm)
- XA485A04AF81D21F345C4: U4447.12 - track end at (299.350, 198.950) (no via site, E4, 117.9702 mm)
- XA83717DFE85A1843AF54: track end at (408.350, 91.230) - J701901.5 (no channel, no region, 112.3197 mm)
- XB1755A15F87901219DD1: U4447.10 - track end at (299.350, 179.950) (no channel, E4, 102.5365 mm)
- XB1B3A0103F218310D268: U5213.5 - J701701.29 (no via site, W1, 69.5402 mm)
- XB1B3A0103F218310D268: U5213.5 - track end at (298.270, 167.360) (no via site, W1, 11.2651 mm)
- XB84D06156CC830BD8E3A: U7106.6 - U7109.5 (no via site, A01, 9.8625 mm)
- XB84D06156CC830BD8E3A: U7109.5 - track end at (291.550, 93.650) (no via site, A01, 102.0714 mm)
- XBA4A69FA6E9B2B2B3585: J701701.33 - U5212.12 (no via site, W1, 87.3386 mm)
- XBA90FAD9780242414663: R7325.1 - J701301.11 (no channel, A03, 113.6119 mm)
- XC0EE167C419B9155F9DB: track end at (390.170, 141.890) - track end at (299.350, 192.950) (no channel, no region, 104.1892 mm)
- XC2784A0CCE9E3E86FB35: track end at (291.800, 107.000) - J701301.39 (no channel, no region, 109.7846 mm)
- XC8AA06D3B926ED6C1B00: track end at (373.850, 183.450) - U8317.5 (no channel, M4A, 110.1427 mm)
- XCC7BE8A53EDC426CC488: RB4307.1 - J701401.15 (no channel, E3, 98.5632 mm)
- XE31A80290D2BC578861C: track end at (309.200, 117.900) - track end at (339.583, 182.917) (no channel, no region, 71.7657 mm)
- XECCA0B06CABC23AB233D: track end at (373.850, 184.450) - U6105.5 (no via site, N1, 86.7526 mm)
- XEE83BB852CD6F6752923: track end at (401.645, 179.625) - J701601.9 (no channel, no region, 124.2652 mm)
- XF12351C36A39088567FF: U8418.12 - track end at (339.583, 185.917) (no channel, M4B, 77.3706 mm)
- XF5B1F529D58D65D4CFCF: D1104.2 - track end at (373.850, 177.450) (no channel, M4A, 100.15 mm)
- XF69333997B8E2F92DE05: track end at (390.170, 135.540) - track end at (299.350, 193.950) (no channel, no region, 107.9815 mm)
- XF8C4861664885936F616: track end at (373.850, 175.450) - U8317.12 (no channel, M4A, 110.1741 mm)
- XFBFE7BE3D8ED3A77CE22: U4647.3 - track end at (299.350, 190.950) (no channel, E6, 144.3035 mm)
- XFD6D3BC4F6CA8CDDDA78: J701601.23 - U4247.3 (no via site, E2, 54.9919 mm)

## Suggested first batch: 10 short Default edges in M4B and M4A

About 10 edges for a first interactive-router trial: Default class, not a link net, still open in branch B, both ends in one region, no end on a panel part (J*, or a D1xxx panel LED); the 6 shortest in M4B and the 4 shortest in M4A, the two densest instances. End coordinates in mm (KiCad board frame) from branch B's open-edge record; no footprint moved between 6b and branch B.

| # | Instance | Net | End A | Face | A x, y (mm) | End B | Face | B x, y (mm) | Distance (mm) | Kind |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | M4B | X134E4973705132A84C3F | D8409.3 | F.Cu | 327.900, 148.188 | U8414.5 | B.Cu | 325.975, 149.270 | 2.21 | no via site |
| 2 | M4B | X1797BCAB44E8DAA4DE00 | U8402.15 | F.Cu | 324.680, 127.545 | R8405.1 | F.Cu | 324.250, 123.675 | 3.89 | no via site |
| 3 | M4B | X80903D5031278C4090D3 | U8418.7 | B.Cu | 311.975, 120.810 | D8429.1 | B.Cu | 317.200, 120.600 | 5.23 | no via site |
| 4 | M4B | XB1BBEEA77EE7384F92A0 | U8404.15 | F.Cu | 311.680, 85.445 | R8425.1 | B.Cu | 322.625, 78.125 | 13.17 | no via site |
| 5 | M4B | X9FB7DB33D0774EE87032 | U8415.2 | F.Cu | 310.100, 113.355 | U8416.3 | F.Cu | 308.830, 126.755 | 13.46 | no via site |
| 6 | M4B | XBBD59402DD97868CDFB7 | D8435.2 | F.Cu | 313.025, 91.675 | D8437.1 | F.Cu | 326.725, 94.075 | 13.91 | no via site |
| 7 | M4A | XCFB92733AF975AE666F0 | R8307.1 | F.Cu | 290.750, 122.500 | track end at (293.495, 124.500) | F.Cu | 293.495, 124.500 | 3.40 | no via site |
| 8 | M4A | XE77F5723F212D8B61446 | R8336.2 | F.Cu | 295.750, 78.875 | U8305.15 | F.Cu | 294.680, 85.445 | 6.66 | no via site |
| 9 | M4A | X6EA77A73C015875EACFB | D8308.3 | F.Cu | 295.387, 136.875 | U8314.3 | B.Cu | 295.363, 146.350 | 9.47 | no via site |
| 10 | M4A | XB3B331A64107EAE5B0EA | R8350.1 | F.Cu | 295.475, 76.750 | U8306.15 | B.Cu | 309.925, 78.150 | 14.52 | no via site |

Ends on different faces need a via; every edge here was left open because the router found no via site or channel, so a hand route may need a via placed off the pad row. A suggestion only; nothing here was routed or checked.

## Branch B closures (small via only)

- class 9 164: net X0257BF44A829B219FC24, ends [['D8319.2', 'D8321.1'], ['U8317.14']]
- swap 20: net XF000B7BEC700117F17B0, ends [['D5226.1', 'U5213.8'], ['D5224.2']]
- swap 28: net X22AC9BD76097EF7D8CF0, ends [['J1501.T'], ['U4302.1']]
- swap 33: net X2F5B823306974898D9F6, ends [['D8410.3', 'R8428.2'], ['U8414.10']]
- swap 44: net X7002CE1A010912D73885, ends [['D4619.2'], ['D4620.2']]
- swap 59: net X6EA12D6C3888DFF4855C, ends [['RB4406.1'], ['RB4405.2']]
- swap 147: net X5B649BA93422930DBFBB, ends [['R8417.1'], ['U8403.16']]

## Acceptance

| Row | Result |
|---|---|
| Inputs | paths and SHA-256 in `inputs.json` and below; counts 282 and 275 confirmed |
| Coverage | every edge has block, region and kind; 18 edge ends lie in no region and say "no region"; cluster NOT AVAILABLE for 0 edges |
| Sums | each table sums to 282 and to 275: yes |
| Rebuild | see `rebuild-check.json` (second run byte-identical) |
| No runs | no oracle, router or heavy run was used |
| `pnpm circuit:check` | see `checks.json` (before and after, exit codes) |

## Inputs

| Input | Path | SHA-256 |
|---|---|---|
| p6b_open_edges | `scripts/stack/studies/jr_pilot6b/open-edges-final.json` | `bb0514d00503d3fec72ed57e6eeb067841dc594b4310a484fabfb9ce5cd86a6d` |
| p6b_result | `scripts/stack/studies/jr_pilot6b/result.json` | `79a973620237e662b64bf2058ee1a39672ed374253c2c7001ebe6ba7062c9c20` |
| p6b_swaps | `scripts/stack/studies/jr_pilot6b/swaps.json` | `e2b39c9c4bd8942cc16d94b0742f3774753f89b0b81333f4071a0c41af7cd46a` |
| p6b_copper_use | `scripts/stack/studies/jr_pilot6b/copper-use.json` | `4d2132a669ab06735f5aa13e804922a899c78861d624aab4640ff80020a446db` |
| p6b_clusters | `/mnt/project-files/osc-fh12-variant/jr-pilot6b/swap/stage2/clusters-s.json.gz` | `cacdce56a333e59bfad2bb7d889aa487d593043039466dc0787ce8655a9a90d2` |
| p7_open_edges_b | `scripts/stack/studies/jr_pilot7/open-edges-b.json` | `3b169b6ff22957e076e9a611e44b487543d92f99409c9970a248b9e6e4dcbd11` |
| p7_branch_b | `scripts/stack/studies/jr_pilot7/branch-b.json` | `452dc1007d944e9b96482e55a515d3c66ae938fd5afe4e93e498cb946d54de60` |
| p7_result | `scripts/stack/studies/jr_pilot7/result.json` | `ea7b5fc15b231950dc4a0050954ff727a20ed3388f2e489a0260a55e3bfa9cdc` |
| p7_rec_b2_rest | `/mnt/project-files/osc-fh12-variant/jr-pilot7/branch-b/stage2/rec-b2-rest.json` | `e4d3d5b41e040b1371a5a6d685909abf33470ba50b6f5c5519905113b393f1ff` |
| p7_rec_b3_swap | `/mnt/project-files/osc-fh12-variant/jr-pilot7/branch-b/stage2/rec-b3-swap.json` | `8787bd7b82847126d7e26368b56daf6d5b5565b8ed08493c0ece2a4fae722349` |
| p7_neckdown_rects | `scripts/stack/studies/jr_pilot7/branch-a/neckdown-removed.json` | `7cf67b967cbd79f4724dd6d9838deeacce9bb685ed0e532b8df5c5ae20c60e3d` |
| p6_stage0 | `scripts/stack/studies/jr_pilot6/stage0.json` | `94ab8d1537ff1082728c00888f8b6b1c61b0ed48fe9d58044e763429ba8e0443` |
| p6_rec6_fanout | `/mnt/project-files/osc-fh12-variant/jr-pilot6/8l/stage2/rec-6-fanout.json` | `2671d5cc2881b3954c3d8adf77a27d3bcf27bad67b25522bc1e7231fd7f1ea1c` |
| board_definition | `design/boards/osc-jack-right.json` | `7b75a58afb864b1566e0dcfda15383b8071ddcc95f592c6070788a5810dba4bc` |
| neckdown_selection | `design/partition/neckdown-areas.json` | `1a1c924c4674d9fdeed2e59fd61fdfe9bd537ca033646ed41f3ef9a1d03b4b04` |

## NOT RUN

- Any routing, placement change or oracle read.
- JL and K lists (JL waits for its fan-out check; K has no routing result).
- Time or effort estimates.
- Region of a track or via end by copper connectivity: it is by point-in-rectangle against the definition regions.
