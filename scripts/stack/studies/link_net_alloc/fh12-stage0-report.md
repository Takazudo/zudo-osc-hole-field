# FH12 source brief Revision 2: stage 0 report (read only)

Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-fh12-source-brief-20261130.md` (Revision 2, DS-284), at
`6502eb7a`, with the recheck `reviews/mc04-fh12-source-brief-recheck-20261130.md` (findings N1 and N6). No generator,
partition, board or gate file was edited. Every board is an unvalidated draft; limits are ASSUMED; nothing is adopted;
#318 stays HOLD. The ruling on items 2 to 5 returns to the design authority before stage 2.

## 1. Producer chain confirmed; nothing in it prevents the stage 2 switch

| Output | Producer (brief) | Found |
| --- | --- | --- |
| `partition.json` connectors and harnesses | `connector_packing35.py`, then `partition35.py` | confirmed. `scripts/partition/regen.sh` runs `connector_packing35.py` (writes `connector-packing-candidate.json`), then `reflow_pins.py`, `k_block_poses.py`, `partition35_floorplan.py`, `partition35_loom.py`, `partition35_mechanical.py`, then `partition35.py`, which writes `design/partition/partition.json` (and `design/boards/*.json`). `harnesses` is copied from the packing candidate (`partition35.py` line 317) |
| Board schematics `boards/<id>/` | `scripts/schgen/project_boards.py` | confirmed; first step of `scripts/schgen/regen-boards.sh`. `project(partition=None)` already takes a partition argument (line 40) |
| Board netlists and `design/reports/board-projection.json` | `verify_cross_board.py --export` | confirmed; second step of `regen-boards.sh`. The netlists land in `schematic/boards/<id>.net` (line 22) |
| `design/reports/board-erc.json` | `check_board_erc.py` | confirmed; last step of `regen-boards.sh` (line 137) |
| `link-gate.json` | `scripts/stack/geometry/links_gate.py`, not in `regen-all.sh` | confirmed; `regen-all.sh` and its `regen.sh` steps do not call it |

- The extra steps between the two partition producers write their own candidate files and take no partition input,
  so the in-memory variant at `project_boards.project(partition=...)` is unaffected. No STOP.

## 2. 196 GH harnesses end on K, with 525 signal nets; K run 2h holds none of their headers

- `partition.json` has 200 harnesses. 196 have an end on K: P 123, JR 30, JL 27, EL 6, and 2 each to O1 to O5. The
  other 4 are JL-P-1 to JL-P-4 (the 8 JL-to-P nets, the K pass-through of the links).
- K run 2h (`.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb`) has 0 of the 196 K header
  references (J900002 to J900400) and 0 JST GH footprints. It has no `J` reference at all.
- Against the DS-284 allocation candidate, 511 of the 525 nets have a link position of their own front board (the 18
  EL nets through the P pass-through). **14 have none: the four harnesses K-O2-1, K-O2-2, K-O4-1 and K-O4-2**
  (`/O2/OCT_SELECTED`, `/O4/OCT_SELECTED` and `OSC_OCT0` to `OSC_OCT5` to each of O2 and O4). No link and no
  stack-candidate pair exists for O2 or O4 (item 5).
- The full list is the appendix, printed by `stage0_gh_on_k.py`.

## 3. The EL-to-K harness rails feed EL's six op-amps and 24 pull-ups; the only other rail path to EL is the rigid joint on record

- Each of the six EL-to-K harnesses (EL-E1 to EL-E6, headers J900379 to J900390) carries +12V, −12V and +5V on pins
  6, 7 and 8, plus AGND on 2 and 4 (`partition.json`). That is 18 rail contacts and 12 AGND contacts per end.
- On EL (schematic netlist of `boards/osc-stage-optical`), +12V and −12V each reach the six OPA4196IDR and six 100 nF
  decouplers; +5V reaches 24 10 kΩ resistors. The six GH headers are EL's only rail entry in the sources.
- In the sources there is no other rail path to EL: `partition.json` `load_side_wires` (18) and `load_side_terminals`
  (36) serve K, JL, JR and P only.
- **N6 confirmed.** In the stack records, each `EL-P-E1`..`EL-P-E6` pair in `design/stack/geometry/stack-candidate.json`
  carries +12V, −12V and +5V (pin map positions 6 to 8; note "all three rails per site (DA-01 D3)"). DS-14 gives 18
  rail positions on EL; DS-17 has EL fed from P through 18 rail contacts. `design/stack/power-posts/README.md`
  ("EL fed from P stays under 8 mV on every rail") moves the EL load from K's planes to P's.
- The P-to-K pass-through pairs `P-K-E1`..`E6` carry no rail (3 signals, 3 AGND). So under the record the harness rail
  contacts are replaced by the EL-P rail contacts, fed from P's own load-side wires, not by a link. This is the stage 0
  ruling the brief asks for; it is not made here.

## 4. The rigid EL-to-P joint exists only as stack geometry: 6 sites, 48 contacts, no part in the sources

- **N1 confirmed.** `stack-candidate.json` has `EL-P-E1`..`EL-P-E6`: 8 positions in 2 rows each, pin map ENV_BUFFER,
  AGND, AGND, NOT_RISE, NOT_FALL, +12V, −12V, +5V. Six sites give 48 contacts: 18 signal, 12 AGND, 18 rail.
- The parts are the CLT-104 socket on EL B.Cu and the TW-04 double-row stacker on the P tab F.Cu (DS-14; socket
  `CLT-104-02-L-D-BE-K-TR` per DS-28). `design/stack/connectors/land-patterns.json` has `clt-d-2x4` and `tw-sm-d-2x4`.
- None of these is a connector part in the sources: `partition.json` has no EL-P connector or harness (EL's only
  connectors are EL-E1-EL to EL-E6-EL). `symbols/zudo-osc-hole-field.kicad_sym`, `footprints/`, the
  `osc-stage-optical` and `osc-control` schematics, `scripts/schgen/*.py` and the component inventory hold no CLT,
  TW-SM or Samtec part, and no owner bundle exists.
- **Correction to the record:** `land-patterns.json` `clt-d-2x4` still names `part_working_code`
  `CLT-104-02-L-D-K-TR`, the top-entry code that DS-28 replaced with `CLT-104-02-L-D-BE-K-TR`.

## 5. O2 and O4 OCT_SELECTED are meant to cross nowhere; the 4 L08 SUB_SEL positions carry the toggle lines instead

- DS-02 (owner) removes the OSC2 and OSC4 octave selectors for SUB toggles; DS-40 retires boards O2 and O4
  (`parameters.json` `retired_boards`).
- The SUB toggle proposal (`design/stack/sub-toggle/README.md` section 5, `spec.json`, status PROPOSAL) removes
  `OCT_SELECTOR` and ties `R_OCT_SER` pin 1 to AGND on K. In the master netlist, `/O2/OCT_SELECTED` joins R1235.1 (K)
  to SW201 (the O2 selector); under the proposal it becomes a K-local net and crosses no joint. The same holds for
  `/O4/OCT_SELECTED`. `OSC_OCT0..5` lose only their O2 and O4 branches.
- The new crossing is the toggle on P to the conditioning on K: `SUB_SEL_A`, AGND, `SUB_SEL_B` per retired selector
  (README section 6; `stack-candidate.json` pairs `P-K-SUB-O2` and `P-K-SUB-O4`, "pin map is a planning assumption
  (ST-06)"). These are the 4 `(planning)` positions on P-K-P-L08 (26, 27, 29, 30), spares in the allocation. They
  carry `SUB_SEL`, not `OCT_SELECTED`.
- The sources do not hold the proposal yet: the master schematic still has SW201 and SW401, the O2 and O4 boards,
  and the K-O2 and K-O4 harnesses (item 2), and no netlist has a `SUB_SEL` net. Until the proposal is in the sources,
  the 14 O2/O4 harness nets have no link and cannot be "kept" (no K header; recheck N7).

## NOT RUN

- Stage 1 and later; no generator edit and no `regen-all.sh` run (not asked).
- Rail current or drop on the EL-P path: only the record's planning figure exists.

## Appendix: GH harnesses with an end on K

Printed by `/home/user/venv312/bin/python scripts/stack/studies/link_net_alloc/stage0_gh_on_k.py
.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb
scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json`. "Rails" are the rail contacts of the K
header; AGND is left out.

| Harness | Other board | K header | Contacts | Signal nets | Rails | On K run 2h |
| --- | --- | --- | --- | --- | --- | --- |
| JL-K-1 | JL | J900002 | 8 | /F1/BP_CORE, /F1/DRY_CORE, /F1/FREQ_BUFFER, /F1/GAIN_BUFFER | none | no |
| JL-K-2 | JL | J900004 | 8 | /F1/HP_CORE, /F1/IN_BUFFER, /F1/LP_CORE, /F1/RES_BUFFER | none | no |
| JL-K-3 | JL | J900006 | 8 | /F2/C29cc99_DRIVE, /F2/C2b02f4_DRIVE, /F2/FREQ_BUFFER, /F2/GAIN_BUFFER | none | no |
| JL-K-4 | JL | J900008 | 8 | /F2/C56c9d6_DRIVE, /F2/IN_BUFFER, /F2/C5d31c8_DRIVE, /F2/RES_BUFFER | none | no |
| JL-K-5 | JL | J900010 | 8 | /F3/BP_CORE, /F3/DRY_CORE, /F3/FREQ_BUFFER, /F3/GAIN_BUFFER | none | no |
| JL-K-6 | JL | J900012 | 8 | /F3/HP_CORE, /F3/IN_BUFFER, /F3/LP_CORE, /F3/RES_BUFFER | none | no |
| JL-K-7 | JL | J900014 | 8 | /H1/IN_BUFFERED, /H1/TRIGGER_BUFFERED, /H2/IN_BUFFERED, /H2/TRIGGER_BUFFERED | none | no |
| JL-K-8 | JL | J900016 | 8 | /M5A/1_BUFFER, /M5A/1_GAIN, /M5A/2_BUFFER, /M5A/2_GAIN | none | no |
| JL-K-9 | JL | J900018 | 8 | /M5A/3_BUFFER, /M5A/3_GAIN, /M5A/4_BUFFER, /M5A/4_GAIN | none | no |
| JL-K-10 | JL | J900020 | 8 | /M5A/5_BUFFER, /M5A/5_GAIN, /M5A/REF5, /M5A/REFN5 | none | no |
| JL-K-11 | JL | J900022 | 8 | /M5A/SUM_POSTLEVEL, /M5A/SUM_PRELEVEL, /M5B/1_BUFFER, /M5B/1_GAIN | none | no |
| JL-K-12 | JL | J900024 | 8 | /M5B/2_BUFFER, /M5B/2_GAIN, /M5B/3_BUFFER, /M5B/3_GAIN | none | no |
| JL-K-13 | JL | J900026 | 8 | /M5B/4_BUFFER, /M5B/4_GAIN, /M5B/5_BUFFER, /M5B/5_GAIN | none | no |
| JL-K-14 | JL | J900028 | 8 | /M5B/REF5, /M5B/REFN5, /M5B/SUM_POSTLEVEL, /M5B/SUM_PRELEVEL | none | no |
| JL-K-15 | JL | J900030 | 8 | /O1/1V_BUFFER, /O1/FM_BUFFER, /O1/PUL_SCALED, /O1/PWM_BUFFER | none | no |
| JL-K-16 | JL | J900032 | 8 | /O1/SAW_SCALED, /O1/SIN_SCALED, /O1/SYNC_BUFFER, /O1/TRI_SCALED | none | no |
| JL-K-17 | JL | J900034 | 8 | /O2/1V_BUFFER, /O2/FM_BUFFER, /O2/PUL_SCALED, /O2/PWM_BUFFER | none | no |
| JL-K-18 | JL | J900036 | 8 | /O2/SAW_SCALED, /O2/SIN_SCALED, /O2/SYNC_BUFFER, /O2/TRI_SCALED | none | no |
| JL-K-19 | JL | J900038 | 8 | /O3/1V_BUFFER, /O3/FM_BUFFER, /O3/PUL_SCALED, /O3/PWM_BUFFER | none | no |
| JL-K-20 | JL | J900040 | 8 | /O3/SAW_SCALED, /O3/SIN_SCALED, /O3/SYNC_BUFFER, /O3/TRI_SCALED | none | no |
| JL-K-21 | JL | J900042 | 8 | /O4/1V_BUFFER, /O4/FM_BUFFER, /O4/C7b4ed2_DRIVE, /O4/PWM_BUFFER | none | no |
| JL-K-22 | JL | J900044 | 8 | /O4/Cc66d82_DRIVE, /O4/SIN_SCALED, /O4/SYNC_BUFFER, /O4/Cec1eaa_DRIVE | none | no |
| JL-K-23 | JL | J900046 | 8 | /O5/1V_BUFFER, /O5/FM_BUFFER, /O5/PUL_SCALED, /O5/PWM_BUFFER | none | no |
| JL-K-24 | JL | J900048 | 8 | /O5/SAW_SCALED, /O5/SIN_SCALED, /O5/SYNC_BUFFER, /O5/TRI_SCALED | none | no |
| JL-K-25 | JL | J900050 | 8 | /W2/BIAS_BUFFER, /W2/FOLD_BUFFER, /W2/IN_BUFFER, /W2/LEVEL_OUT | none | no |
| JL-K-26 | JL | J900399 | 8 | /F1/C9fcdd2_LED_A, /F1/C9fcdd2_LED_K, /F1/Cb3d4a2_LED_A, /F1/Cb3d4a2_LED_K | none | no |
| JL-K-27 | JL | J900400 | 8 | /F1/Cb6d8fd_LED_A, /F1/Cb6d8fd_LED_K, /F1/Cfc4b03_LED_A, /F1/Cfc4b03_LED_K | none | no |
| JR-K-1 | JR | J900060 | 8 | /A01/IN_BUFFER, /A01/OFFSET_BUFFER, /A01/REF5, /A01/REFN5 | none | no |
| JR-K-2 | JR | J900062 | 8 | /A01/SUM_NEG, /A02/IN_BUFFER, /A02/OFFSET_BUFFER, /A02/REF5 | none | no |
| JR-K-3 | JR | J900064 | 8 | /A02/REFN5, /A02/SUM_NEG, /A03/IN_BUFFER, /A03/OFFSET_BUFFER | none | no |
| JR-K-4 | JR | J900066 | 8 | /A03/REF5, /A03/REFN5, /A03/SUM_NEG, /A04/IN_BUFFER | none | no |
| JR-K-5 | JR | J900068 | 8 | /A04/OFFSET_BUFFER, /A04/REF5, /A04/REFN5, /A04/SUM_NEG | none | no |
| JR-K-6 | JR | J900070 | 8 | /A05/IN_BUFFER, /A05/OFFSET_BUFFER, /A05/REF5, /A05/REFN5 | none | no |
| JR-K-7 | JR | J900072 | 8 | /A05/SUM_NEG, /A06/IN_BUFFER, /A06/OFFSET_BUFFER, /A06/REF5 | none | no |
| JR-K-8 | JR | J900074 | 8 | /A06/REFN5, /A06/SUM_NEG, /E1/BIP_CORE, /E1/ENV_BUFFER | none | no |
| JR-K-9 | JR | J900076 | 8 | /E1/EOC, /E1/FALL_BUFFER, /E1/RISE_BUFFER, /E1/SIG_BUFFER | none | no |
| JR-K-10 | JR | J900078 | 8 | /E1/STAGE_HIGH, /E2/BIP_CORE, /E2/ENV_BUFFER, /E2/EOC | none | no |
| JR-K-11 | JR | J900080 | 8 | /E2/FALL_BUFFER, /E2/RISE_BUFFER, /E2/SIG_BUFFER, /E2/STAGE_HIGH | none | no |
| JR-K-12 | JR | J900082 | 8 | /M4A/C320656_LED_K, /E3/ENV_BUFFER, /M4A/Cd59875_LED_A, /E3/FALL_BUFFER | none | no |
| JR-K-13 | JR | J900084 | 8 | /E3/RISE_BUFFER, /E3/SIG_BUFFER, /M4A/Cd59875_LED_K, /E4/BIP_CORE | none | no |
| JR-K-14 | JR | J900086 | 8 | /E4/ENV_BUFFER, /E4/EOC, /E4/FALL_BUFFER, /E4/RISE_BUFFER | none | no |
| JR-K-15 | JR | J900088 | 8 | /E4/SIG_BUFFER, /E4/STAGE_HIGH, /E5/BIP_CORE, /E5/ENV_BUFFER | none | no |
| JR-K-16 | JR | J900090 | 8 | /E5/EOC, /E5/FALL_BUFFER, /E5/RISE_BUFFER, /E5/SIG_BUFFER | none | no |
| JR-K-17 | JR | J900092 | 8 | /E5/STAGE_HIGH, /E6/BIP_CORE, /E6/ENV_BUFFER, /E6/EOC | none | no |
| JR-K-18 | JR | J900094 | 8 | /E6/FALL_BUFFER, /E6/RISE_BUFFER, /E6/SIG_BUFFER, /E6/STAGE_HIGH | none | no |
| JR-K-19 | JR | J900096 | 8 | /M4A/1_BUFFER, /M4A/1_GAIN, /M4A/2_BUFFER, /M4A/2_GAIN | none | no |
| JR-K-20 | JR | J900098 | 8 | /M4A/3_BUFFER, /M4A/Cf876de_LED_A, /M4A/4_BUFFER, /M4A/Cf876de_LED_K | none | no |
| JR-K-21 | JR | J900100 | 8 | /M4A/ATTEN_BUFFER, /M4A/REF5, /M4A/REFN5, /M4A/SUM_POSTVCA | none | no |
| JR-K-22 | JR | J900102 | 8 | /M4A/SUM_PRELEVEL, /M4B/1_BUFFER, /M4B/1_GAIN, /M4B/2_BUFFER | none | no |
| JR-K-23 | JR | J900104 | 8 | /M4B/2_GAIN, /M4B/3_BUFFER, /M4B/3_GAIN, /M4B/4_BUFFER | none | no |
| JR-K-24 | JR | J900106 | 8 | /M4B/4_GAIN, /M4B/ATTEN_BUFFER, /M4B/REF5, /M4B/REFN5 | none | no |
| JR-K-25 | JR | J900108 | 8 | /M4B/SUM_POSTVCA, /M4B/SUM_PRELEVEL, /N1/BLUE_LEVEL, /N1/BROWN_LEVEL | none | no |
| JR-K-26 | JR | J900110 | 8 | /N1/PINK_LEVEL, /N1/WHITE_LEVEL, /W1/BIAS_BUFFER, /W1/FOLD_BUFFER | none | no |
| JR-K-27 | JR | J900112 | 8 | /W1/IN_BUFFER, /W1/LEVEL_OUT | none | no |
| JR-K-28 | JR | J900396 | 8 | /E3/C5dbedd_DRIVE, /E3/C8c002f_LED_A, /E3/C8c002f_LED_K, /E3/C9f1934_LED_A | none | no |
| JR-K-29 | JR | J900397 | 8 | /E3/C9f1934_LED_K, /E3/Cae74f8_LED_A, /E3/Cae74f8_LED_K, /E3/Caf802b_DRIVE | none | no |
| JR-K-30 | JR | J900398 | 8 | /E3/Ce82060_DRIVE, /M4A/C2169e5_LED_A, /M4A/C2169e5_LED_K, /M4A/C320656_LED_A | none | no |
| K-O1-1 | O1 | J900113 | 7 | /O1/OCT_SELECTED, OSC_OCT0, OSC_OCT1, OSC_OCT2 | none | no |
| K-O1-2 | O1 | J900115 | 7 | OSC_OCT3, OSC_OCT4, OSC_OCT5 | none | no |
| K-O2-1 | O2 | J900117 | 7 | /O2/OCT_SELECTED, OSC_OCT0, OSC_OCT1, OSC_OCT2 | none | no |
| K-O2-2 | O2 | J900119 | 7 | OSC_OCT3, OSC_OCT4, OSC_OCT5 | none | no |
| K-O3-1 | O3 | J900121 | 7 | /O3/OCT_SELECTED, OSC_OCT0, OSC_OCT1, OSC_OCT2 | none | no |
| K-O3-2 | O3 | J900123 | 7 | OSC_OCT3, OSC_OCT4, OSC_OCT5 | none | no |
| K-O4-1 | O4 | J900125 | 7 | /O4/OCT_SELECTED, OSC_OCT0, OSC_OCT1, OSC_OCT2 | none | no |
| K-O4-2 | O4 | J900127 | 7 | OSC_OCT3, OSC_OCT4, OSC_OCT5 | none | no |
| K-O5-1 | O5 | J900129 | 7 | /O5/OCT_SELECTED, OSC_OCT0, OSC_OCT1, OSC_OCT2 | none | no |
| K-O5-2 | O5 | J900131 | 7 | OSC_OCT3, OSC_OCT4, OSC_OCT5 | none | no |
| K-P-1 | P | J900133 | 3 | /A01/C38cac0_W, /A01/Cc045d2_W | none | no |
| K-P-2 | P | J900135 | 3 | /A01/IN_REMOTE, /A01/REF5 | none | no |
| K-P-3 | P | J900137 | 3 | /A01/REFN5, /A02/C38cac0_W | none | no |
| K-P-4 | P | J900139 | 3 | /A02/Cc045d2_W, /A02/IN_REMOTE | none | no |
| K-P-5 | P | J900141 | 3 | /A02/REF5, /A02/REFN5 | none | no |
| K-P-6 | P | J900143 | 3 | /A03/C38cac0_W, /A03/Cc045d2_W | none | no |
| K-P-7 | P | J900145 | 3 | /A03/IN_REMOTE, /A03/REF5 | none | no |
| K-P-8 | P | J900147 | 3 | /A03/REFN5, /A04/C38cac0_W | none | no |
| K-P-9 | P | J900149 | 3 | /A04/Cc045d2_W, /A04/IN_REMOTE | none | no |
| K-P-10 | P | J900151 | 3 | /A04/REF5, /A04/REFN5 | none | no |
| K-P-11 | P | J900153 | 3 | /A05/C38cac0_W, /A05/Cc045d2_W | none | no |
| K-P-12 | P | J900155 | 3 | /A05/IN_REMOTE, /A05/REF5 | none | no |
| K-P-13 | P | J900157 | 3 | /A05/REFN5, /A06/C38cac0_W | none | no |
| K-P-14 | P | J900159 | 3 | /A06/Cc045d2_W, /A06/IN_REMOTE | none | no |
| K-P-15 | P | J900161 | 3 | /A06/REF5, /A06/REFN5 | none | no |
| K-P-16 | P | J900163 | 3 | /E1/ASR_RAW, /E1/CURVED | none | no |
| K-P-17 | P | J900165 | 3 | /E1/Cb80f06_W, /E1/Cd69090_W | none | no |
| K-P-18 | P | J900167 | 3 | /E1/LOOP_RAW, /E1/REF5 | none | no |
| K-P-19 | P | J900169 | 3 | /E1/STAGE_FALL, /E1/TRIG_ACTIVE | none | no |
| K-P-20 | P | J900171 | 3 | /E2/ASR_RAW, /E2/CURVED | none | no |
| K-P-21 | P | J900173 | 3 | /E2/Cb80f06_W, /E2/Cd69090_W | none | no |
| K-P-22 | P | J900175 | 3 | /E2/LOOP_RAW, /E2/REF5 | none | no |
| K-P-23 | P | J900177 | 3 | /E2/STAGE_FALL, /E2/TRIG_ACTIVE | none | no |
| K-P-24 | P | J900179 | 3 | /E3/ASR_RAW, /E3/CURVED | none | no |
| K-P-25 | P | J900181 | 3 | /E3/Cb80f06_W, /E3/Cd69090_W | none | no |
| K-P-26 | P | J900183 | 3 | /E3/LOOP_RAW, /E3/REF5 | none | no |
| K-P-27 | P | J900185 | 3 | /E3/STAGE_FALL, /E3/TRIG_ACTIVE | none | no |
| K-P-28 | P | J900187 | 3 | /E4/ASR_RAW, /E4/CURVED | none | no |
| K-P-29 | P | J900189 | 3 | /E4/Cb80f06_W, /E4/Cd69090_W | none | no |
| K-P-30 | P | J900191 | 3 | /E4/LOOP_RAW, /E4/REF5 | none | no |
| K-P-31 | P | J900193 | 3 | /E4/STAGE_FALL, /E4/TRIG_ACTIVE | none | no |
| K-P-32 | P | J900195 | 3 | /E5/ASR_RAW, /E5/CURVED | none | no |
| K-P-33 | P | J900197 | 3 | /E5/Cb80f06_W, /E5/Cd69090_W | none | no |
| K-P-34 | P | J900199 | 3 | /E5/LOOP_RAW, /E5/REF5 | none | no |
| K-P-35 | P | J900201 | 3 | /E5/STAGE_FALL, /E5/TRIG_ACTIVE | none | no |
| K-P-36 | P | J900203 | 3 | /E6/ASR_RAW, /E6/CURVED | none | no |
| K-P-37 | P | J900205 | 3 | /E6/Cb80f06_W, /E6/Cd69090_W | none | no |
| K-P-38 | P | J900207 | 3 | /E6/LOOP_RAW, /E6/REF5 | none | no |
| K-P-39 | P | J900209 | 3 | /E6/STAGE_FALL, /E6/TRIG_ACTIVE | none | no |
| K-P-40 | P | J900211 | 3 | /F1/C14689f_W, /F1/C2b474d_W | none | no |
| K-P-41 | P | J900213 | 3 | /F1/C8c344f_W, /F1/Ca72ec0_W | none | no |
| K-P-42 | P | J900215 | 3 | /F1/Cb3b460_W, /F1/Cb5b1dc_W | none | no |
| K-P-43 | P | J900217 | 3 | /F1/FREQ_REMOTE, /F1/GAIN_REMOTE | none | no |
| K-P-44 | P | J900219 | 3 | /F1/REF5, /F1/RES_REMOTE | none | no |
| K-P-45 | P | J900221 | 3 | /F2/C14689f_W, /F2/C2b474d_W | none | no |
| K-P-46 | P | J900223 | 3 | /F2/C8c344f_W, /F2/Ca72ec0_W | none | no |
| K-P-47 | P | J900225 | 3 | /F2/Cb3b460_W, /F2/Cb5b1dc_W | none | no |
| K-P-48 | P | J900227 | 3 | /F2/FREQ_REMOTE, /F2/GAIN_REMOTE | none | no |
| K-P-49 | P | J900229 | 3 | /F2/REF5, /F2/RES_REMOTE | none | no |
| K-P-50 | P | J900231 | 3 | /F3/C14689f_W, /F3/C2b474d_W | none | no |
| K-P-51 | P | J900233 | 3 | /F3/C8c344f_W, /F3/Ca72ec0_W | none | no |
| K-P-52 | P | J900235 | 3 | /F3/Cb3b460_W, /F3/Cb5b1dc_W | none | no |
| K-P-53 | P | J900237 | 3 | /F3/FREQ_REMOTE, /F3/GAIN_REMOTE | none | no |
| K-P-54 | P | J900239 | 3 | /F3/REF5, /F3/RES_REMOTE | none | no |
| K-P-55 | P | J900241 | 3 | /H1/BUTTON_ACTIVE, /H1/RAW_HELD | none | no |
| K-P-56 | P | J900243 | 3 | /H2/BUTTON_ACTIVE, /H2/RAW_HELD | none | no |
| K-P-57 | P | J900245 | 3 | /M4A/1_REMOTE, /M4A/2_REMOTE | none | no |
| K-P-58 | P | J900247 | 3 | /M4A/3_REMOTE, /M4A/4_REMOTE | none | no |
| K-P-59 | P | J900249 | 3 | /M4A/ATTEN_REMOTE, /M4A/C154038_W | none | no |
| K-P-60 | P | J900251 | 3 | /M4A/C1c45d6_W, /M4A/C24ce01_W | none | no |
| K-P-61 | P | J900253 | 3 | /M4A/C38051c_W, /M4A/C75c2e7_W | none | no |
| K-P-62 | P | J900255 | 3 | /M4A/Ca1191c_W, /M4A/REF5 | none | no |
| K-P-63 | P | J900257 | 3 | /M4B/1_REMOTE, /M4B/2_REMOTE | none | no |
| K-P-64 | P | J900259 | 3 | /M4B/3_REMOTE, /M4B/4_REMOTE | none | no |
| K-P-65 | P | J900261 | 3 | /M4B/ATTEN_REMOTE, /M4B/C154038_W | none | no |
| K-P-66 | P | J900263 | 3 | /M4B/C1c45d6_W, /M4B/C24ce01_W | none | no |
| K-P-67 | P | J900265 | 3 | /M4B/C38051c_W, /M4B/C75c2e7_W | none | no |
| K-P-68 | P | J900267 | 3 | /M4B/Ca1191c_W, /M4B/REF5 | none | no |
| K-P-69 | P | J900269 | 3 | /M5A/1_REMOTE, /M5A/2_REMOTE | none | no |
| K-P-70 | P | J900271 | 3 | /M5A/3_REMOTE, /M5A/4_REMOTE | none | no |
| K-P-71 | P | J900273 | 3 | /M5A/5_REMOTE, /M5A/C0f3556_W | none | no |
| K-P-72 | P | J900275 | 3 | /M5A/C2c2153_W, /M5A/C445167_W | none | no |
| K-P-73 | P | J900277 | 3 | /M5A/Ca92eeb_W, /M5A/Cb103af_W | none | no |
| K-P-74 | P | J900279 | 3 | /M5A/Ce67982_W, /M5A/LEVEL_REMOTE | none | no |
| K-P-75 | P | J900281 | 3 | /M5B/1_REMOTE, /M5B/2_REMOTE | none | no |
| K-P-76 | P | J900283 | 3 | /M5B/3_REMOTE, /M5B/4_REMOTE | none | no |
| K-P-77 | P | J900285 | 3 | /M5B/5_REMOTE, /M5B/C0f3556_W | none | no |
| K-P-78 | P | J900287 | 3 | /M5B/C2c2153_W, /M5B/C445167_W | none | no |
| K-P-79 | P | J900289 | 3 | /M5B/Ca92eeb_W, /M5B/Cb103af_W | none | no |
| K-P-80 | P | J900291 | 3 | /M5B/Ce67982_W, /M5B/LEVEL_REMOTE | none | no |
| K-P-81 | P | J900293 | 3 | /O1/C1eb779_W, /O1/C42d8cd_W | none | no |
| K-P-82 | P | J900295 | 3 | /O1/C83f36b_W, /O1/Ca449b7_W | none | no |
| K-P-83 | P | J900297 | 3 | /O1/Ce35646_W, /O1/FM_REMOTE | none | no |
| K-P-84 | P | J900299 | 3 | /O1/HARD_DRIVE, /O1/LFO_REF | none | no |
| K-P-85 | P | J900301 | 3 | /O1/LOCAL_REF5, /O1/LOCAL_REFN5 | none | no |
| K-P-86 | P | J900303 | 3 | /O1/PWM_REMOTE, /O1/RANGE_CV | none | no |
| K-P-87 | P | J900305 | 3 | /O1/SOFT_DRIVE, /O1/SYNC_GATE | none | no |
| K-P-88 | P | J900307 | 3 | /O2/C1eb779_W, /O2/C42d8cd_W | none | no |
| K-P-89 | P | J900309 | 3 | /O2/C83f36b_W, /O2/Ca449b7_W | none | no |
| K-P-90 | P | J900311 | 3 | /O2/Ce35646_W, /O2/FM_REMOTE | none | no |
| K-P-91 | P | J900313 | 3 | /O2/HARD_DRIVE, /O2/LFO_REF | none | no |
| K-P-92 | P | J900315 | 3 | /O2/LOCAL_REF5, /O2/LOCAL_REFN5 | none | no |
| K-P-93 | P | J900317 | 3 | /O2/PWM_REMOTE, /O2/RANGE_CV | none | no |
| K-P-94 | P | J900319 | 3 | /O2/SOFT_DRIVE, /O2/SYNC_GATE | none | no |
| K-P-95 | P | J900321 | 3 | /O3/C1eb779_W, /O3/C42d8cd_W | none | no |
| K-P-96 | P | J900323 | 3 | /O3/C83f36b_W, /O3/Ca449b7_W | none | no |
| K-P-97 | P | J900325 | 3 | /O3/Ce35646_W, /O3/FM_REMOTE | none | no |
| K-P-98 | P | J900327 | 3 | /O3/HARD_DRIVE, /O3/LFO_REF | none | no |
| K-P-99 | P | J900329 | 3 | /O3/LOCAL_REF5, /O3/LOCAL_REFN5 | none | no |
| K-P-100 | P | J900331 | 3 | /O3/PWM_REMOTE, /O3/RANGE_CV | none | no |
| K-P-101 | P | J900333 | 3 | /O3/SOFT_DRIVE, /O3/SYNC_GATE | none | no |
| K-P-102 | P | J900335 | 3 | /O4/C1eb779_W, /O4/C42d8cd_W | none | no |
| K-P-103 | P | J900337 | 3 | /O4/C83f36b_W, /O4/Ca449b7_W | none | no |
| K-P-104 | P | J900339 | 3 | /O4/Ce35646_W, /O4/FM_REMOTE | none | no |
| K-P-105 | P | J900341 | 3 | /O4/HARD_DRIVE, /O4/LFO_REF | none | no |
| K-P-106 | P | J900343 | 3 | /O4/LOCAL_REF5, /O4/LOCAL_REFN5 | none | no |
| K-P-107 | P | J900345 | 3 | /O4/PWM_REMOTE, /O4/RANGE_CV | none | no |
| K-P-108 | P | J900347 | 3 | /O4/SOFT_DRIVE, /O4/SYNC_GATE | none | no |
| K-P-109 | P | J900349 | 3 | /O5/C1eb779_W, /O5/C42d8cd_W | none | no |
| K-P-110 | P | J900351 | 3 | /O5/C83f36b_W, /O5/Ca449b7_W | none | no |
| K-P-111 | P | J900353 | 3 | /O5/Ce35646_W, /O5/FM_REMOTE | none | no |
| K-P-112 | P | J900355 | 3 | /O5/HARD_DRIVE, /O5/LFO_REF | none | no |
| K-P-113 | P | J900357 | 3 | /O5/LOCAL_REF5, /O5/LOCAL_REFN5 | none | no |
| K-P-114 | P | J900359 | 3 | /O5/PWM_REMOTE, /O5/RANGE_CV | none | no |
| K-P-115 | P | J900361 | 3 | /O5/SOFT_DRIVE, /O5/SYNC_GATE | none | no |
| K-P-116 | P | J900363 | 3 | /W1/C4c1698_W, /W1/C629978_W | none | no |
| K-P-117 | P | J900365 | 3 | /W1/C75db46_W, /W1/Cb36f8a_W | none | no |
| K-P-118 | P | J900367 | 3 | /W1/FOLD_REMOTE, /W1/LEVEL_REMOTE | none | no |
| K-P-119 | P | J900369 | 3 | /W1/REF5, /W1/REFN5 | none | no |
| K-P-120 | P | J900371 | 3 | /W2/C4c1698_W, /W2/C629978_W | none | no |
| K-P-121 | P | J900373 | 3 | /W2/C75db46_W, /W2/Cb36f8a_W | none | no |
| K-P-122 | P | J900375 | 3 | /W2/FOLD_REMOTE, /W2/LEVEL_REMOTE | none | no |
| K-P-123 | P | J900377 | 3 | /W2/REF5, /W2/REFN5 | none | no |
| EL-E1 | EL | J900380 | 8 | /E1/ENV_BUFFER, /E1/NOT_RISE, /E1/NOT_FALL | +12V, +5V, -12V | no |
| EL-E2 | EL | J900382 | 8 | /E2/ENV_BUFFER, /E2/NOT_RISE, /E2/NOT_FALL | +12V, +5V, -12V | no |
| EL-E3 | EL | J900384 | 8 | /E3/ENV_BUFFER, /E3/NOT_RISE, /E3/NOT_FALL | +12V, +5V, -12V | no |
| EL-E4 | EL | J900386 | 8 | /E4/ENV_BUFFER, /E4/NOT_RISE, /E4/NOT_FALL | +12V, +5V, -12V | no |
| EL-E5 | EL | J900388 | 8 | /E5/ENV_BUFFER, /E5/NOT_RISE, /E5/NOT_FALL | +12V, +5V, -12V | no |
| EL-E6 | EL | J900390 | 8 | /E6/ENV_BUFFER, /E6/NOT_RISE, /E6/NOT_FALL | +12V, +5V, -12V | no |
