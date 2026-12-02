# JR relief analysis (DS-314)

Status: UNVALIDATED DRAFT, analysis only. Brief `mc04-jr-relief-analysis-brief-20261202.md` Revision 1. Start commit `ac4c326b` (regen-all.sh changed no tracked file). Inputs: JR pilot 4 at `ac4c326b` (boards after class 5, their class 1 to 6 proposals and fan-out record, the final open edges), the via-site census at `26ceffbe` with its per-pin records, the bare `mnta-` copies of JR, JL and K, and the three board definitions, all read only. No part moved, no rule changed, no copper added to any board, nothing routed. Limits marked ASSUMED in the brief stay ASSUMED. Two earlier attempts failed or were stopped before the recorded run; see the attempts section near the end. Record fixes after the result review `reviews/mc04-jr-relief-analysis-result-review-20261202.md` (1e4fb4a6) were computed from the same run outputs; no measure was rerun.

An unsited pin is a pin of the class 6 fan-out set with no via site within 3.0 mm on the board after class 5: 555 on 6L and 558 on 8L. The fan-out is replayed with pilot 4's own legality (its `s2_exact` and `s2_fanout` modules, by path); the replay reproduces the pilot's record and proposal exactly on both branches before any figure is used.

## Causes: 334 of 555 unsited pins (6L) and 332 of 558 (8L) are Ground class; 190 and 190 AGND pins are blocked in the whole ring by their own package under the 0.50 mm Ground stub, not by placement

Main cause = the obstacle removing the largest share of the 3.0 mm ring (every candidate site of the search). Ties: obstacles are ordered by share, largest first; equal shares by kind in the order same-face pad, opposite-face pad, hole, keep-out, FH12 land row, board edge, earlier copper, outside the -12V target, inverting-node copper (relief_geom.KIND_ORDER); then by identity. 104 own-part rows (6L) and 105 (8L) tie with their next cause, 93 at share 1.0 with class 2 m1, 3 at share below 1.0 with class 5 local (6L); the next cause is always recorded beside the main cause.

The own part is a multi-pad IC for 356 of the 362 own-part pins (6L). By net class and share of the ring:

| Own part as main cause | 6L share 1.0 | 6L share below 1.0 | 8L share 1.0 | 8L share below 1.0 |
| --- | ---: | ---: | ---: | ---: |
| Ground | 190 | 43 | 190 | 42 |
| Rails | 0 | 0 | 0 | 0 |
| signal (Default) | 0 | 129 | 0 | 130 |

Share 1.0 means the own package rejects every candidate. On 6L these 190 pins are all AGND, on OPA4197IPWR 6, TMUX7412FRRPR 184. The term is pilot 4's Ground stub, 0.50 mm wide with 0.25 mm clearance (`jr_pilot4/s2_fanout.py:11`). A stub starts at the pad centre, so it fails wherever an other-net pad of the same part lies within 0.25 + 0.25 + 0.01 = 0.51 mm of that centre. That holds for 176 of the 190 (nearest other-net pad 0.45 mm from the centre; a 0.20 mm Default stub would need 0.36 mm). The other 14 are the TMUX7412FRRPR exposed pad 17, ringed by its perimeter pads. No placement shift and no Default via size reaches these pins; only the Ground stub or a via-in-pad term would. That term is named, not judged here.

| Main cause by net class | 6L Ground | 6L Rails | 6L signal | 8L Ground | 8L Rails | 8L signal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| another part's pad (opposite face) | 33 | 3 | 21 | 32 | 3 | 21 |
| earlier copper | 49 | 2 | 54 | 49 | 2 | 58 |
| inverting-node copper | 14 | 0 | 0 | 14 | 0 | 0 |
| keep-out | 5 | 1 | 11 | 5 | 1 | 11 |
| own part | 233 | 0 | 129 | 232 | 0 | 130 |

| Main cause | 6L pins | 6L edges at stake | 8L pins | 8L edges at stake |
| --- | ---: | ---: | ---: | ---: |
| own part | 362 | 109 | 362 | 103 |
| earlier copper | 105 | 50 | 109 | 49 |
| another part's pad (opposite face) | 57 | 20 | 56 | 15 |
| keep-out | 17 | 8 | 17 | 6 |
| inverting-node copper | 14 | 1 | 14 | 0 |

| Main cause apart from the own part | 6L pins | 8L pins |
| --- | ---: | ---: |
| earlier copper | 352 | 357 |
| opposite-face pad | 140 | 139 |
| inverting-node copper | 26 | 25 |
| keep-out | 22 | 22 |
| same-face pad | 8 | 8 |
| none (only the own part blocks) | 7 | 7 |

- 6L edges at stake: 183 of the 183 final "no via site" edges end at an unsited pin; 154 unsited pins end one, and 401 were joined by classes 7 to 9. Every "no via site" edge is accounted for; no difference to explain.
- 8L edges at stake: 169 of the 169 final "no via site" edges end at an unsited pin; 142 unsited pins end one, and 416 were joined by classes 7 to 9. Every "no via site" edge is accounted for; no difference to explain.

The edges-at-stake column adds to 188 (6L) and 173 (8L), not 183 and 169: 5 and 4 edges end at two unsited pins with different main causes and are counted under both.

| Edges at stake by block type | 6L pins | 6L edges | 8L pins | 8L edges |
| --- | ---: | ---: | ---: | ---: |
| offset | 190 | 65 | 190 | 62 |
| envelope | 191 | 65 | 192 | 60 |
| mix4_vca | 127 | 40 | 129 | 33 |
| wavefolder | 42 | 9 | 42 | 10 |
| no region (board_interfaces) | 3 | 3 | 3 | 3 |
| noise | 2 | 1 | 2 | 1 |
| total (each edge once) | 555 | 183 | 558 | 169 |

Per-pin rows: `pins-6l.json`, `pins-8l.json` (main cause, next cause, shares by kind, the six largest obstacles, edges at stake). Every obstacle of every pin: the durable `obstacles-6l.json`, `obstacles-8l.json`.

## Repeats: 162 pin roles (6L) and 164 (8L) are unsited in at least half of their block's instances

Block type = the family of the schematic sheet that names the region instance; role = the part's symbol placement in that sheet (identical across instances of one template) and the pad number.

| Branch | Repeating roles (pins) | Repeating roles by block type | Of these, unsited in every instance | Single roles (pins) | One-instance types: roles (pins) | No region: roles (pins) |
| --- | --- | --- | --- | --- | --- | --- |
| 6L | 162 (397) | envelope 30, mix4_vca 100, offset 32 | envelope 11, mix4_vca 27, offset 9 | 88 (111) | 44 (44; noise, wavefolder) | 3 (3) |
| 8L | 164 (399) | envelope 30, mix4_vca 102, offset 32 | envelope 11, mix4_vca 27, offset 9 | 89 (112) | 44 (44; noise, wavefolder) | 3 (3) |

Instances per block type on JR: envelope 6, mix4_vca 2, noise 1, offset 6, wavefolder 1. With two instances (mix4_vca) one unsited instance is already half, so every unsited mix4_vca role counts as repeating; the column of roles unsited in every instance separates them. Every role is listed in `analysis.json` (`measure2_repeats`).

One-instance types (noise and wavefolder on JR) are set apart: a single instance cannot show a repeat. This is a reading of the brief, whose literal rule would count every such role as repeating. Package variants hold different roles, so a role may exist in fewer instances than its type has. Counted over the instances that hold the role (two or more), 141 roles repeat on 6L and 142 on 8L; 47 and 47 are unsited in every holding instance, the same roles as the every-instance list below. 25 roles (6L) and 26 (8L) are held by one instance only and are unsited there; they are listed after it.

Roles unsited in every instance of their block type (6L; 8L marks where it differs). The class column shows the Ground-stub term of the causes section: "Ground, own 1.0" means the pin's own package takes the whole ring.

| Block type | Role (symbol@sheet position, pad) | Instances | Class, cause | 8L |
| --- | --- | --- | --- | --- |
| envelope | TMUX7412FRRPR@447.04,50.8+4u pad 3 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,50.8+4u pad 9 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,50.8+4u pad 12 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,50.8+4u pad 14 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,82.55+4u pad 9 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,82.55+4u pad 12 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@447.04,82.55+4u pad 14 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@1005.84,50.8+4u pad 3 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@1005.84,50.8+4u pad 9 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@1005.84,50.8+4u pad 12 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| envelope | TMUX7412FRRPR@1005.84,50.8+4u pad 14 | E1, E2, E3, E4, E5, E6 | Ground, own 1.0 | same |
| mix4_vca | GRM188R71H104KA93D@490.22,485.14 pad 2 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@109.22,294.64+4u pad 3 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@109.22,294.64+4u pad 9 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@109.22,294.64+4u pad 12 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@109.22,294.64+4u pad 14 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@617.22,104.14+4u pad 3 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@617.22,104.14+4u pad 9 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@617.22,104.14+4u pad 12 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@617.22,104.14+4u pad 14 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 1 | M4A, M4B | Default | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 3 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 5 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 6 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 7 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 8 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 9 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 12 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 13 | M4A, M4B | Ground | same |
| mix4_vca | TMUX7412FRRPR@680.72,142.24+4u pad 14 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@744.22,180.34+4u pad 1 | M4A, M4B | Default | same |
| mix4_vca | TMUX7412FRRPR@744.22,180.34+4u pad 3 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@744.22,180.34+4u pad 9 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@744.22,180.34+4u pad 12 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@744.22,180.34+4u pad 14 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@807.72,218.44+4u pad 3 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@807.72,218.44+4u pad 12 | M4A, M4B | Ground, own 1.0 | same |
| mix4_vca | TMUX7412FRRPR@807.72,218.44+4u pad 14 | M4A, M4B | Ground, own 1.0 | same |
| offset | OPA4197IPWR@807.72,180.34+4u pad 10 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@172.72,104.14+4u pad 3 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@172.72,104.14+4u pad 9 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@172.72,104.14+4u pad 12 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@172.72,104.14+4u pad 14 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@553.72,66.04+4u pad 3 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@553.72,66.04+4u pad 9 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@553.72,66.04+4u pad 12 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |
| offset | TMUX7412FRRPR@553.72,66.04+4u pad 14 | A01, A02, A03, A04, A05, A06 | Ground, own 1.0 | same |

Roles held by one instance only, unsited there (6L; 8L marks where it differs):

| Block type | Role (symbol@sheet position, pad) | Holding instance | Class, cause | 8L |
| --- | --- | --- | --- | --- |
| envelope | OPA4197IPWR@345.44,558.8+4u pad 1 | E3 | Default | same |
| envelope | OPA4197IPWR@345.44,558.8+4u pad 3 | E3 | Default | same |
| envelope | OPA4197IPWR@345.44,558.8+4u pad 5 | E3 | Default | same |
| envelope | OPA4197IPWR@345.44,558.8+4u pad 12 | E3 | Default | same |
| mix4_vca | BAS16GW_QX@553.72,599.44 pad 1 | M4B | Default | same |
| mix4_vca | GRM188R71H104KA93D@109.22,675.64 pad 2 | M4B | Ground | same |
| mix4_vca | OPA4196IDR@172.72,637.54+4u pad 2 | M4A | Default | same |
| mix4_vca | OPA4196IDR@172.72,637.54+4u pad 3 | M4A | Default | same |
| mix4_vca | OPA4196IDR@172.72,637.54+4u pad 10 | M4A | Default | same |
| mix4_vca | OPA4196IDR@172.72,637.54+4u pad 14 | M4A | Default | same |
| mix4_vca | OPA4196IDR@490.22,637.54+4u pad 1 | M4B | Default | same |
| mix4_vca | OPA4196IDR@490.22,637.54+4u pad 3 | M4B | Default | same |
| mix4_vca | OPA4196IDR@490.22,637.54+4u pad 5 | M4B | Default | same |
| mix4_vca | OPA4196IDR@490.22,637.54+4u pad 7 | M4B | Default | same |
| mix4_vca | OPA4196IDR@490.22,637.54+4u pad 10 | M4B | Default | same |
| mix4_vca | OPA4196IDR@1061.72,447.04+4u pad 2 | M4B | Default | same |
| mix4_vca | OPA4196IDR@1061.72,447.04+4u pad 5 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 3 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 5 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 10 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 12 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 14 | M4B | Default | same |
| mix4_vca | OPA4197IPWR@1061.72,447.04+4u pad 3 | M4A | Default | same |
| mix4_vca | OPA4197IPWR@1061.72,447.04+4u pad 5 | M4A | Default | same |
| mix4_vca | RC0603FR-07100KL@363.22,599.44 pad 2 | M4B | Ground | same |
| mix4_vca | OPA4197IPWR@172.72,637.54+4u pad 1 | (8L only) | | unsited on 8L only |

## Shifts: 35 of 57 pins (6L) and 34 of 56 (8L) in the brief's scope have a one-part shift within 2.0 mm; only 9 and 8 of these also clear existing copper (10 per branch with the extension)

Scope (brief): main cause a pad of another part. A shift keeps every courtyard clear (no new overlap), keeps the part inside its region, and keeps the moved part's other pins sited; parts in the lock, locked footprints, FH12 connectors and mounting holes never move. Whether the moved pads also keep their clearance to the existing copper of other nets is recorded, not required. Two interpretations, both mine:

- INTERPRETATION: "sited state unchanged" read as every pin the fan-out sited still gets a site; a gain is not a failure; unsited pins of the moved part and neighbours of a moved blocking part are not checked.
- INTERPRETATION beyond the brief: pins whose main cause is their own part and whose next cause is a pad of another part. It is recorded apart. 41 of its 91 pins (6L) and 42 of 91 (8L) have an own-part share of 1.0 (the Ground stub term); no shift can free them and none was found (0 and 0).

Clearing existing copper matters: a shift whose moved pads come within class clearance of another net's class 1 to 5 copper would need that copper rerouted, which this study does not assess.

| Branch | Brief scope: found / pins | Extension: found / pins | Found clearing existing copper (both scopes) | Found by distance in mm (both scopes) | Pins with no shift search |
| --- | --- | --- | --- | --- | --- |
| 6L | 35 / 57 | 18 / 91 | 10 | 0.25: 36, 0.5: 5, 0.75: 1, 1.0: 3, 1.25: 4, 1.5: 2, 2.0: 2 | 407 |
| 8L | 34 / 56 | 17 / 91 | 10 | 0.25: 35, 0.5: 4, 0.75: 1, 1.0: 3, 1.25: 5, 1.5: 1, 2.0: 2 | 411 |

Shifts found (the only placement content of this study; none is applied):

| Branch | Scope | Pin | Moved part | Direction (deg) | Distance (mm) | Clears existing copper |
| --- | --- | --- | --- | ---: | ---: | --- |
| 6L | brief | C4619.2 | U4502 (blocking part) | 270 | 0.25 | no |
| 6L | brief | C5221.2 | U5212 (blocking part) | 45 | 0.25 | no |
| 6L | brief | C8320.2 | C8320 (own part) | 180 | 0.5 | yes |
| 6L | brief | C8321.2 | U4104 (blocking part) | 45 | 0.25 | no |
| 6L | brief | C8418.2 | C8418 (own part) | 180 | 0.5 | yes |
| 6L | brief | D4407.1 | D4401 (blocking part) | 0 | 0.25 | yes |
| 6L | brief | D4601.2 | D4601 (own part) | 0 | 0.25 | no |
| 6L | brief | D8409.1 | D8409 (own part) | 135 | 0.25 | yes |
| 6L | brief | D8437.1 | D4102 (blocking part) | 135 | 0.25 | yes |
| 6L | brief | R4608.1 | R4608 (own part) | 180 | 0.25 | yes |
| 6L | brief | R4608.2 | U4502 (blocking part) | 270 | 1.0 | no |
| 6L | brief | R7326.2 | U7309 (blocking part) | 180 | 0.5 | no |
| 6L | brief | R8405.2 | R8405 (own part) | 270 | 1.0 | yes |
| 6L | brief | R8406.2 | R8406 (own part) | 270 | 1.0 | yes |
| 6L | brief | R8418.1 | R8418 (own part) | 225 | 0.25 | yes |
| 6L | brief | U4204.7 | U4204 (own part) | 0 | 0.25 | no |
| 6L | brief | U4204.8 | U4204 (own part) | 0 | 0.25 | no |
| 6L | brief | U4403.16 | U4447 (blocking part) | 225 | 0.25 | no |
| 6L | brief | U4404.5 | U4404 (own part) | 0 | 0.25 | no |
| 6L | brief | U4404.6 | U4404 (own part) | 0 | 0.25 | no |
| 6L | brief | U4404.7 | U4404 (own part) | 0 | 0.25 | no |
| 6L | brief | U4404.8 | U4404 (own part) | 0 | 0.25 | no |
| 6L | brief | U4404.13 | U4404 (own part) | 180 | 0.25 | no |
| 6L | brief | U7402.6 | U7403 (blocking part) | 0 | 0.25 | no |
| 6L | brief | U7402.7 | U7403 (blocking part) | 0 | 0.25 | no |
| 6L | brief | U8303.8 | U8303 (own part) | 0 | 0.25 | no |
| 6L | brief | U8305.5 | U8305 (own part) | 0 | 1.25 | no |
| 6L | brief | U8305.6 | U8305 (own part) | 0 | 1.25 | no |
| 6L | brief | U8305.7 | U8305 (own part) | 0 | 1.25 | no |
| 6L | brief | U8305.8 | U8305 (own part) | 0 | 1.25 | no |
| 6L | brief | U8403.5 | U8403 (own part) | 45 | 0.25 | no |
| 6L | brief | U8403.6 | U8403 (own part) | 45 | 0.25 | no |
| 6L | brief | U8403.7 | U8403 (own part) | 0 | 0.25 | no |
| 6L | brief | U8403.8 | U8403 (own part) | 0 | 0.25 | no |
| 6L | brief | U8406.7 | U8406 (own part) | 135 | 0.25 | no |
| 6L | extension | D1302.2 | RB4111 (blocking part) | 0 | 2.0 | no |
| 6L | extension | R7130.2 | R7130 (own part) | 0 | 0.25 | yes |
| 6L | extension | U4104.8 | U4104 (own part) | 45 | 0.25 | no |
| 6L | extension | U4104.16 | U8304 (blocking part) | 0 | 1.5 | no |
| 6L | extension | U4146.3 | U4146 (own part) | 90 | 0.5 | no |
| 6L | extension | U4246.2 | U4204 (blocking part) | 0 | 0.25 | no |
| 6L | extension | U4304.6 | U4304 (own part) | 0 | 0.25 | no |
| 6L | extension | U4304.7 | U4304 (own part) | 0 | 0.25 | no |
| 6L | extension | U4402.7 | U4402 (own part) | 270 | 0.25 | no |
| 6L | extension | U4404.17 | U4404 (own part) | 0 | 0.25 | no |
| 6L | extension | U4446.2 | U4404 (blocking part) | 180 | 0.25 | no |
| 6L | extension | U4503.1 | U4503 (own part) | 135 | 0.25 | no |
| 6L | extension | U5203.15 | U5203 (own part) | 270 | 2.0 | no |
| 6L | extension | U7303.8 | U7303 (own part) | 225 | 0.25 | no |
| 6L | extension | U7408.6 | U7408 (own part) | 0 | 0.5 | no |
| 6L | extension | U7602.6 | R7606 (blocking part) | 270 | 1.5 | no |
| 6L | extension | U8315.3 | U8315 (own part) | 180 | 0.25 | no |
| 6L | extension | U8317.2 | U8303 (blocking part) | 0 | 0.75 | no |
| 8L | brief | C4619.2 | U4502 (blocking part) | 270 | 0.25 | no |
| 8L | brief | C5221.2 | U5212 (blocking part) | 45 | 0.25 | no |
| 8L | brief | C8321.2 | C8321 (own part) | 225 | 1.25 | no |
| 8L | brief | C8418.2 | C8418 (own part) | 180 | 0.5 | yes |
| 8L | brief | D4407.1 | D4401 (blocking part) | 0 | 0.25 | yes |
| 8L | brief | D4601.2 | D4601 (own part) | 0 | 0.25 | no |
| 8L | brief | D8409.1 | D8409 (own part) | 135 | 0.25 | yes |
| 8L | brief | D8437.1 | D4102 (blocking part) | 135 | 0.25 | yes |
| 8L | brief | R4608.1 | R4608 (own part) | 180 | 0.25 | yes |
| 8L | brief | R4608.2 | U4502 (blocking part) | 270 | 1.0 | no |
| 8L | brief | R7326.2 | U7309 (blocking part) | 180 | 0.5 | no |
| 8L | brief | R8405.2 | R8405 (own part) | 270 | 1.0 | yes |
| 8L | brief | R8406.2 | R8406 (own part) | 270 | 1.0 | yes |
| 8L | brief | R8418.1 | R8418 (own part) | 225 | 0.25 | yes |
| 8L | brief | U4204.7 | U4204 (own part) | 0 | 0.25 | no |
| 8L | brief | U4204.8 | U4204 (own part) | 0 | 0.25 | no |
| 8L | brief | U4403.16 | U4447 (blocking part) | 225 | 0.25 | no |
| 8L | brief | U4404.5 | U4404 (own part) | 0 | 0.25 | no |
| 8L | brief | U4404.6 | U4404 (own part) | 0 | 0.25 | no |
| 8L | brief | U4404.7 | U4404 (own part) | 0 | 0.25 | no |
| 8L | brief | U4404.8 | U4404 (own part) | 0 | 0.25 | no |
| 8L | brief | U4404.13 | U4404 (own part) | 180 | 0.25 | no |
| 8L | brief | U7402.6 | U7403 (blocking part) | 0 | 0.25 | no |
| 8L | brief | U7402.7 | U7403 (blocking part) | 0 | 0.25 | no |
| 8L | brief | U8303.8 | U8303 (own part) | 0 | 0.25 | no |
| 8L | brief | U8305.5 | U8305 (own part) | 0 | 1.25 | no |
| 8L | brief | U8305.6 | U8305 (own part) | 0 | 1.25 | no |
| 8L | brief | U8305.7 | U8305 (own part) | 0 | 1.25 | no |
| 8L | brief | U8305.8 | U8305 (own part) | 0 | 1.25 | no |
| 8L | brief | U8403.5 | U8403 (own part) | 45 | 0.25 | no |
| 8L | brief | U8403.6 | U8403 (own part) | 45 | 0.25 | no |
| 8L | brief | U8403.7 | U8403 (own part) | 0 | 0.25 | no |
| 8L | brief | U8403.8 | U8403 (own part) | 0 | 0.25 | no |
| 8L | brief | U8406.7 | U8406 (own part) | 135 | 0.25 | no |
| 8L | extension | D1302.2 | RB4111 (blocking part) | 0 | 2.0 | no |
| 8L | extension | R7130.2 | R7130 (own part) | 0 | 0.25 | yes |
| 8L | extension | U4104.8 | RB4106 (blocking part) | 0 | 0.25 | yes |
| 8L | extension | U4146.3 | U4146 (own part) | 90 | 0.5 | no |
| 8L | extension | U4246.2 | U4204 (blocking part) | 0 | 0.25 | no |
| 8L | extension | U4304.6 | U4304 (own part) | 0 | 0.25 | no |
| 8L | extension | U4304.7 | U4304 (own part) | 0 | 0.25 | no |
| 8L | extension | U4402.7 | U4402 (own part) | 270 | 0.25 | no |
| 8L | extension | U4404.17 | U4404 (own part) | 0 | 0.25 | no |
| 8L | extension | U4446.2 | U4404 (blocking part) | 180 | 0.25 | no |
| 8L | extension | U4503.1 | U4503 (own part) | 135 | 0.25 | no |
| 8L | extension | U5203.15 | U5203 (own part) | 270 | 2.0 | no |
| 8L | extension | U7303.8 | U7303 (own part) | 225 | 0.25 | no |
| 8L | extension | U7408.6 | U7408 (own part) | 0 | 0.5 | no |
| 8L | extension | U7602.6 | R7606 (blocking part) | 270 | 1.5 | no |
| 8L | extension | U8315.3 | U8315 (own part) | 180 | 0.25 | no |
| 8L | extension | U8317.2 | U8303 (blocking part) | 0 | 0.75 | no |

Reasons the trials failed for pins with no shift: 6L: pin gets no site 92, courtyard leaves its region 33, courtyard overlaps J1402 13, courtyard overlaps D4110 12, courtyard overlaps J1404 12, courtyard overlaps J1502 11; 8L: pin gets no site 93, courtyard leaves its region 33, courtyard overlaps J1402 13, courtyard overlaps D4110 12, courtyard overlaps J1404 12, courtyard overlaps J1502 11.

## Room: courtyards cover 37% to 80% of the region areas; the largest free rectangle is at most 681.4 mm2

All courtyards of the face inside the region rectangle (cut to the board), and the region instance's own parts; largest free axis-aligned rectangle on a 0.25 mm grid.

| Region | Face | Region mm2 | Courtyard share | Own parts' share | Largest free rectangle (w x h mm) |
| --- | --- | ---: | ---: | ---: | --- |
| A01 | F.Cu | 2334 | 71% | 30% | 35.0 x 2.25 |
| A02 | F.Cu | 2155 | 75% | 30% | 36.75 x 2.25 |
| A03 | F.Cu | 2854 | 77% | 23% | 42.75 x 2.25 |
| A04 | F.Cu | 2686 | 74% | 11% | 1.0 x 50.5 |
| A05 | F.Cu | 3487 | 80% | 16% | 0.75 x 40.5 |
| A06 | F.Cu | 4619 | 75% | 13% | 34.25 x 2.25 |
| E1 | F.Cu | 1395 | 74% | 9% | 5.0 x 8.5 |
| E2 | F.Cu | 433 | 48% | 45% | 6.75 x 9.75 |
| E3 | F.Cu | 409 | 37% | 32% | 6.0 x 11.25 |
| E4 | F.Cu | 1491 | 67% | 58% | 4.75 x 11.25 |
| E5 | F.Cu | 3600 | 75% | 23% | 5.25 x 11.0 |
| E6 | F.Cu | 1669 | 69% | 55% | 5.25 x 11.0 |
| M4A | F.Cu | 3431 | 74% | 10% | 4.75 x 19.75 |
| M4B | F.Cu | 3473 | 69% | 12% | 6.75 x 21.5 |
| N1 | F.Cu | 932 | 78% | 30% | 6.25 x 6.75 |
| W1 | F.Cu | 2039 | 74% | 20% | 3.5 x 20.75 |
| A01 | B.Cu | 2017 | 37% | 17% | 36.25 x 14.5 |
| A02 | B.Cu | 2717 | 42% | 13% | 8.75 x 44.5 |
| A03 | B.Cu | 3087 | 38% | 12% | 43.75 x 11.5 |
| A04 | B.Cu | 4238 | 40% | 6% | 59.25 x 11.5 |
| A05 | B.Cu | 3941 | 43% | 9% | 52.5 x 11.5 |
| A06 | B.Cu | 3383 | 56% | 13% | 7.5 x 21.0 |
| E1 | B.Cu | 4492 | 51% | 13% | 54.25 x 6.25 |
| E2 | B.Cu | 1821 | 42% | 31% | 6.5 x 26.0 |
| E3 | B.Cu | 1849 | 48% | 10% | 7.0 x 26.0 |
| E4 | B.Cu | 2359 | 52% | 23% | 9.75 x 25.5 |
| E5 | B.Cu | 4041 | 50% | 14% | 9.75 x 25.5 |
| E6 | B.Cu | 4651 | 50% | 11% | 9.75 x 25.5 |
| M4A | B.Cu | 3197 | 47% | 16% | 10.0 x 26.0 |
| M4B | B.Cu | 4524 | 50% | 17% | 51.75 x 6.0 |
| N1 | B.Cu | 808 | 46% | 0% | 29.0 x 6.0 |
| W1 | B.Cu | 1760 | 48% | 21% | 45.5 x 6.0 |

## Via sizes: a 0.5/0.25 mm Default via cuts the unsited fan-out pins by 40 (6L) and 43 (8L); 0.45/0.20 mm by 61 and 65

Only Default-class pins can change: at most 215 of 555 unsited pins (6L) and 220 of 558 (8L). The other 340 (Ground 334, Rails 6; 6L) and 338 (Ground 332, Rails 6; 8L) keep the 0.7/0.3 mm Rails or Ground via and their stub, as the brief requires.

Size-dependent terms: the via disk (diameter) in every pad, copper, hole, keep-out, FH12-row and -12V test; the drill in the 0.25 mm hole-to-hole test; and the search start, which is the via radius + 0.05 mm beyond the pad edge, so a smaller via is also tried closer to the pad. Every clearance value, the 0.20 mm Default stub, the reaches, the directions and the order are unchanged, so no legality term changes its meaning.

| Fan-out on the board after class 5 | 0.6/0.3 sited (unsited) | 0.5/0.25 sited (unsited) | 0.45/0.20 sited (unsited) | freed / lost at 0.5 | freed / lost at 0.45 |
| --- | --- | --- | --- | --- | --- |
| 6L | 1573 (555) | 1613 (515) | 1634 (494) | 45 / 5 | 67 / 6 |
| 8L | 1570 (558) | 1613 (515) | 1635 (493) | 48 / 5 | 71 / 6 |

| Census, bare board | Via | Free 1.0 / 2.0 / 3.0 mm | Greedy 1.0 / 2.0 / 3.0 mm |
| --- | --- | --- | --- |
| JR (2280 pins) | 0.45/0.2 | 2040 / 2121 / 2155 | 1952 / 2019 / 2046 |
| JR (2280 pins) | 0.5/0.25 | 2018 / 2108 / 2142 | 1919 / 1996 / 2023 |
| JR (2280 pins) | 0.6/0.3 | 1983 / 2081 / 2122 | 1862 / 1940 / 1972 |
| JL (2385 pins) | 0.45/0.2 | 2115 / 2205 / 2251 | 2005 / 2088 / 2137 |
| JL (2385 pins) | 0.5/0.25 | 2092 / 2197 / 2245 | 1958 / 2059 / 2112 |
| JL (2385 pins) | 0.6/0.3 | 2046 / 2176 / 2230 | 1904 / 2024 / 2074 |
| K (13677 pins) | 0.45/0.2 | 12555 / 12885 / 12963 | 12171 / 12423 / 12493 |
| K (13677 pins) | 0.5/0.25 | 12382 / 12818 / 12937 | 11815 / 12116 / 12202 |
| K (13677 pins) | 0.6/0.3 | 12303 / 12786 / 12923 | 11523 / 11874 / 11978 |

Fabricator rows, quoted from the retained capture `circuit-dev-resources:distributor-captures/jlcpcb-web/zudo-osc-hole-field-pcb-capabilities-20261201/jlcpcb-pcb-capabilities-owner-browser-save-20261201.zip` (commit `17ed358`, SHA-256 `abbf2c1e99547294cbdac0ddf2817495741b7e57c6fbfceff9310c5fa3521f55`; page SHA-256 `dd1c1999962631f40303100913a76e5ce677448083b07609d5e471dafa8d6242`; owner browser save of 2026-12-01, a planning basis):

- Min. Via hole size/diameter: "0.15/0.25mm" / "(0.1mm/0.2mm only available for board thickness ≤1mm; ENIG/OSP surface finish required)" / "1-layer (NPTH only): 0.3 mm hole size / 0.5 mm via diameter" / "2-layer: 0.15mm hole size / 0.25mm via diameter (0.1mm hole size / 0.2mm via diameter only available for board thickness ≤1mm; ENIG/OSP surface finish required)" / "Multilayer: 0.15 mm hole size / 0.25 mm via diameter (0.1mm hole size / 0.2mm via diameter only available for board thickness ≤1mm; ENIG/OSP surface finish required)" / "① Via diameter should be 0.1mm(0.15mm preferred) larger than Via hole size." / "② Preferred Min. Via hole size: 0.2mm" / "③ 0.1mm or 0.15mm hole size with any size via diameter, and 0.2mm or 0.25mm hole size with via diameter less than 0.45mm, will cost more. Please select corresponding via size option when placing order."
- Via Hole-to-Hole Spacing: "0.2mm"
- Average Hole Plating Thickness: "18μm"
- Hole Position Tolerance: "±0.075 mm"
- PTH annular ring: "≧0.20mm" / "2-layer:" / "1 oz: Recommended 0.25 mm or above; absolute minimum 0.18 mm" / "2 oz: 0.254 mm or above" / "Multilayer:" / "1 oz: Recommended 0.20 mm or above; absolute minimum 0.15 mm" / "2 oz: 0.254 mm or above"
- Inner layer via hole to copper clearance: "0.2mm"
- Via hole to Track: "0.2mm"
- Min. track width and spacing (2 oz): "0.16 / 0.16 mm (6.5 / 6.5 mil)" / "2-layer: 0.16 / 0.16 mm (6.5 / 6.5 mil)" / "Multilayer: 0.15 / 0.15 mm (6 / 6 mil)"
- A via annular-ring minimum: absent; the capture names an annular ring only for PTH pads, NPTH pads and blind slots (the PTH row is quoted above).

Annular ring by arithmetic, (diameter - drill) / 2: 0.15 mm at 0.6/0.3, 0.125 mm at 0.5/0.25 and at 0.45/0.20. Whether any size is acceptable at 2 oz is NOT RUN.

## Shared blocks: 5 of JR's 5 block types recur on K (envelope, mix4_vca, noise, offset, wavefolder), 1 on JL (wavefolder)

| Block type | JR instances | JL instances | K instances | Source-specification families |
| --- | ---: | ---: | ---: | --- |
| envelope | 6 | 0 | 6 | JR: E1=envelope, E2=envelope_tssop_e2, E3=envelope_tssop_e3, E4=envelope_tssop_e4_e5, E5=envelope_tssop_e4_e5, E6=envelope; K: E1=envelope, E2=envelope_tssop_e2, E3=envelope_tssop_e3, E4=envelope_tssop_e4_e5, E5=envelope_tssop_e4_e5, E6=envelope |
| mix4_vca | 2 | 0 | 2 | JR: M4A=mix4_vca_tssop_m4a, M4B=mix4_vca_tssop_m4b; K: M4A=mix4_vca_tssop_m4a, M4B=mix4_vca_tssop_m4b |
| noise | 1 | 0 | 1 | JR: N1=noise; K: N1=noise |
| offset | 6 | 0 | 6 | JR: A01=offset, A02=offset, A03=offset, A04=offset_tssop, A05=offset, A06=offset; K: A01=offset, A02=offset, A03=offset, A04=offset_tssop, A05=offset, A06=offset |
| wavefolder | 1 | 1 | 2 | JL: W2=wavefolder; JR: W1=wavefolder_tssop; K: W1=wavefolder_tssop, W2=wavefolder |

## Acceptance: every row passes

| Row | Result |
| --- | --- |
| Inputs | copies equal to their hash lines before (True) and after (True); lock byte-equal (True); changes since the start commit only under this folder (True) |
| Placement | 0 footprints moved, rotated or flipped; 0 board files written |
| Coverage | measures 1 to 7; unsited pins without a cause row: 6L 0, 8L 0 |
| Consistency | unsited counts equal pilot 4's fan-out records (6L 555, 8L 558); edges at stake vs "no via site" edges: 6L 183 of 183, 8L 169 of 169; 0.6/0.3 mm column equal to pilot 4 (True) and to the census (True) |
| Reproducibility | a second run into `.circuit-cache/jr-relief-scratch/run2/out` gave byte-identical records (8 files compared: analysis.json, pins-6l.json, pins-8l.json, shifts.json, via-sizes.json, relief-6l.svgz, relief-8l.svgz, durable-files.sha256) |
| Exit | run.sh and analysis.py exit non-zero on a STOP or a failed row; failed rows in this run: 0; this run exited 0 |

## NOT RUN: routing, applying shifts, via acceptability, electrical effects and physical fit

- Routing of any kind, and any estimate of channels gained.
- Applying a shift, changing a net class or changing a board definition.
- Whether a smaller via is acceptable at 2 oz: current, annular ring, plating, the fabricator review.
- Electrical effect of moving a part: loop areas at bypass capacitors, inverting-node lengths.
- Physical fit, link geometry after a shift (the moved part's class 1 to 5 copper stays where it is), and any first article.

## Two earlier attempts failed before the two complete runs; their logs are kept

Neither attempt produced records; every figure here comes from the two later complete runs, each started from an empty folder. The logs are copied to `logs/` in the durable folder and listed in `durable-files.sha256`.

| Attempt | What happened | Log |
| --- | --- | --- |
| 1: first full run (`run1.sh`) | every measure computed, then `analysis.py` stopped at the picture step with `KeyError: "another part's pad (opposite-face face)"` (a cause label with no picture colour); heavy-guard FAIL, exit 1 after 1,455 s; no records written | `logs/run1.log` |
| 2: separate via-size census (`sizes.sh`) | stopped on purpose with exit 143 after about 530 s, because the next full run repeats the same census; its partial rows were not used | `logs/sizes.log` |
| Dev runs | short runs with `RELIEF_DEV_LIMIT` to time the class 6 replay (6L: 555 unsited pins, 515 s); not records | `logs/dev-6l.log` |

Scripts changed after these attempts, before the two complete runs:

- `analysis.py`: an explicit same-face or opposite-face label for another part's pad (the attempt 1 fix), the repeat columns, and no copy of the trace into the study folder.
- `fanout_trace.py`: the dev limit hooks removed, and the class 6 rule written into its output.
- `readme.py`: written to match.

The other logs in `logs/` are the start record, the regeneration, `pnpm circuit:check` before and after, the final log of both complete runs and the reproducibility compare, and the wrapper scripts.

## Files: scripts, records and the durable per-pin folder

| File | Content |
| --- | --- |
| `run.sh` | the whole run: inputs check, oracle reads, measures, inputs check, scope check, records |
| `seed.py` | seeds `.circuit-cache/jr-relief-<name>/` and checks every copy against its hash line and the lock |
| `relief_oracle.py` | footprints and courtyards of a board (KiCad oracle, read only) |
| `relief_geom.py` | pilot 4's Exact tests with every obstacle named, the via drill as an argument and a moved-part view |
| `fanout_trace.py` | measures 1, 4 and the fan-out half of 6 (exact replay of class 6 first) |
| `sizes_census.py` | measure 6 on the bare boards with the census's own legality |
| `blocks.py` | measures 2 (block types and roles), 5 and 7 |
| `fab_rows.py` | fabricator rows from the retained capture |
| `analysis.py` | records, pictures; readme.py writes this file |
| `analysis.json` | every measure, acceptance and NOT RUN |
| `pins-6l.json, pins-8l.json` | one row per unsited pin |
| `shifts.json` | measure 4 per pin, found or not, with trial failure counts |
| `via-sizes.json` | measure 6 and the quoted fabricator rows |
| `relief-6l.svgz, relief-8l.svgz` | unsited pins by main cause; filled dot: shift found |
| `durable-files.sha256` | hash list of `/mnt/project-files/osc-fh12-variant/jr-relief/` |

