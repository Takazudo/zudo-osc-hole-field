# MC-04 S3 tie electrical review (DS-344 step 1)

Date 2026-12-07. Reviewer: DS-03 (design authority). Desk review, read
only. The reviewer wrote the position terms of DS-343 that are tested here, and did not write the move, the tie
census or the link allocation.

Every board is an unvalidated draft. This is a paper review: no simulation and no measurement exists for any tie.
It qualifies nothing. Nothing is adopted and #318 stays HOLD.

## Verdict: 0 ties are unacceptable; 21 are acceptable as placed, 51 need a change and 3 are open

| Kind | Ties | Acceptable | Change: position | Change: ruling | Change: ruling and position | Open |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Jack input | 22 | 10 | 12 | 0 | 0 | 0 |
| Jack output | 15 | 8 | 4 | 0 | 0 | 3 |
| Magnitude LED net | 34 | 0 | 0 | 30 | 4 | 0 |
| Clip LED net | 4 | 3 | 1 | 0 | 0 | 0 |
| Sum | 75 | 21 | 17 | 30 | 4 | 3 |

The allocation should not be regenerated from the stage 1d positions as they are.

## Inputs read

| Input | Path |
| --- | --- |
| Tie census and positions | `scripts/stack/studies/jr_ways_out/s1d-ties.json` (75 rows, `links_after`, `led_currents`) at `c9192e94` |
| Link record | `design/stack/geometry/links/link-gate.json` (JR-K links L01 to L07, classes, parameters) |
| Cell definitions | `design/standard/electrical-standard.json` (`input_fault_switch`, `high_impedance_input`, `summing_node_input`, `general_output`, `magnitude_indicator`, `clip_detector`) |
| Cell currents | `design/reports/current/cells.json` |
| Connector facts | owner bundle `component-hirose-fh12-0-5sh`, `facts.json` |
| Link rules | campaign decisions DS-77 and DS-120 |

## Electrical figures per kind, from the cell definitions

| Kind | What drives the cable | Load on the cable | Level | Bandwidth | Source |
| --- | --- | --- | --- | --- | --- |
| Jack input | the external patch source, impedance unknown; nothing when unpatched | TMUX7412F S1 on K, then about 100 kΩ (R_IN to a virtual ground, or R_PD to AGND); which variant each input uses was not read | ±5 V nominal; ±12 V continuous fault range | audio or CV, set by the external source | `input_fault_switch`, `summing_node_input`, `high_impedance_input` |
| Jack output | op-amp follower through 2 × 499 Ω, both on K, so 998 Ω at the cable | the external load; the standard assumes 10 kΩ to 100 kΩ | ±5 V nominal; an external ±12 V fault gives up to 24.05 mA | audio (SUM, OUT), slow (ENV, BIP), gate edges (EOC, STG); edge rate unknown | `general_output` |
| Magnitude LED net | op-amp output and its feedback node through BAS16 bridge diodes on K | white LED on JR | LED current abs(MONITOR)/5.6 kΩ: 0.25 mA typical, 1.25 mA planning, 4.762 mA worst; net voltage steps by about two diode drops plus the LED drop at each zero crossing (DERIVED from the bridge, value unknown) | follows the monitored signal, up to audio, with slew-limited steps | `magnitude_indicator`, `led_currents` |
| Clip LED anode | +12 V through 22.1 kΩ on K | red LED on JR | about 1.1 mA when on; near +12 V when off | switches with the comparator | `clip_detector` |
| Clip LED cathode | LM393 open-collector pair on K, low level is −12 V | red LED on JR | swings about 24 V; 1.1 mA | fast falling edge, edge rate unknown; flicker at threshold is allowed by the cell | `clip_detector` |

Common to all ties:

- **Cable.** 40-way FFC `C26618`, 50.0 mm, on L01 to L07. L08 is not placed; the same part is assumed.
- **Connector rating.** FH12: 0.5 A DC per contact, 50 V AC (owner bundle). The largest tie current is 24.05 mA
  and the largest swing about 24 V, so both are inside the rating.
- **Unknown for every tie.** Conductor capacitance and mutual capacitance of the FFC, conductor and contact
  resistance, op-amp and comparator edge rates, and the coupling of the tracks on JR and K at each end.

## Finding 1: both LED nets of 17 magnitude indicators cross the link, against the standard's own note

- **The note.** `magnitude_indicator` says: "Driver stays with LED on its board; only buffered MONITOR plus
  adjacent analog return cross a connector."
- **What S3 does.** The amplifier, the four BAS16 diodes and the 5.6 kΩ sense resistor move to K. The LED stays
  on JR. LED_A and LED_K cross, 34 nets.
- **Why it matters.** The LED sits on the DC diagonal of a diode bridge. At each zero crossing of the monitored
  signal both LED nets step by several volts at the amplifier's slew rate. These are repeating edges at the
  signal frequency on a cable shared with jack inputs.
- **Precedent, not a ruling.** The tracked allocation already carries 14 such nets on JR-K (`/E3/…_LED_A/K`,
  `/M4A/C2169e5…`, `C320656…`, `Cd59875…`, `Cf876de…`, class ANALOGUE). I found no decision row that permits
  the departure from the note.
- **Return path.** The LED current leaves on one net and returns on the other, in adjacent positions. It does
  not return through link grounds or K's ground. That part of the placement is sound.

Two ways to resolve it, for a ruling:

| Way | What changes | Effect |
| --- | --- | --- |
| A: keep the drivers on JR | per indicator, one amplifier section, four diodes and one resistor stay on JR; one MONITOR net crosses in place of two LED nets | meets the standard; 17 fewer link signals; no step edges on the cable; about 90 parts stay on JR, so the stage 3 figure of 139 no longer applies |
| B: record a deviation | LED nets cross as trialled; they are grouped away from jack inputs and analogue lines (finding 2) | keeps the stage 3 figure; crosstalk from LED edges stays unmeasured and needs a bench check |

## Finding 2: 12 jack inputs sit one ground away from an edge source or a precision line

The DS-343 terms required a ground on both sides of a jack input. They did not look at the next signal beyond
that ground, and they did not consider existing link nets. A single grounded conductor between two lines reduces
coupling but does not remove it; the residual is unknown.

- **Next to LED nets (10):** `M4A/1_TIP`, `M4A/2_TIP`, `M4A/3_TIP`, `M4A/4_TIP`, `M4B/1_TIP`, `M4B/3_TIP`,
  `M4B/4_TIP`, `E5/FALL_TIP`, `E5/SIG_TIP`, `E3/RISE_TIP`. (Ten names; `M4A/3_TIP` and `M4A/4_TIP` are also in
  the next group.)
- **Next to a precision reference (2):** `M4A/3_TIP` beside `A02/REF5`; `M4A/4_TIP` beside `A02/REFN5`. Here
  the jack line is the aggressor: it carries an external signal of up to ±12 V.
- **Next to a gate output (2):** `M4B/2_TIP` beside `E5/STG_TIP`; `W1/FOLD_TIP` beside `E5/EOC_TIP`.
- **Worst case.** An unpatched input presents about 100 kΩ. Coupled edges then enter a mixer sum or a control
  input directly. With a low-impedance source patched in, the effect is much smaller.
- **Change.** A jack input has only grounds, unused positions or other jack inputs within two positions. The
  eight links hold 144 signals in 320 positions, so this fits without another link.

## Finding 3: three outputs are on outer positions and two gate outputs face jack inputs

- **Outer positions.** `M4A/SUM_TIP` (L01.1), `M4B/SUM_TIP` (L04.40) and `E5/STG_TIP` (L05.1) have a ground on
  one side only. DS-77 allows a single logic line there; these are two audio mixer outputs and a gate. Interior
  positions are free (L06.33, 35, 37; L07.3 to 17).
- **Gate edges.** `E5/STG_TIP` and `E5/EOC_TIP` are each one ground away from a jack input. A reorder inside L06
  fixes `E5/EOC_TIP` (for example exchanging it with `E5/ENV_TIP`).
- **Output stability.** The cable sits after 998 Ω, so its capacitance is isolated from the amplifier. No
  concern.

## Finding 4: the M4A clip LED pair is one unused position from an analogue core line

- `M4A/C8321d8_LED_A` (L04.25) has `E2/BIP_CORE` at L04.23, with one unused position between.
- The pair's cathode swings about 24 V with a fast falling edge and may flicker at threshold. It is the largest
  edge among the ties.
- **Change.** Move the pair so that only LED nets or grounds lie within two positions, as the M4B clip pair
  already has.

## Finding 5: three E3 outputs have no traced driver

`E3/BIP_TIP`, `E3/STG_TIP` and `E3/EOC_TIP` end at a 499 Ω resistor in the census, and the amplifier was not
reached within three parts. If they follow `general_output` like the other twelve, they are acceptable as
placed. That is not confirmed, so their verdict is open.

## Finding 6: jack ground reference and fault paths are acceptable on paper, with unknowns

- **Reference.** Jack sleeves stay on JR's AGND; the circuits are on K's AGND. Any voltage between the two
  appears in series with all 37 jack signals. None of the S3 nets is a PRECISION class line, so millivolt
  offsets are tolerable. The offset itself is unknown.
- **Grounds available.** JR-K has 111 ground positions, and every unused position is tied to AGND on both
  boards (DS-77). This holds only if the regenerated boards really tie them.
- **Supply return.** `link-gate.json` lists separate power fixings (`POWER-…`). I did not confirm that JR's
  supply return avoids the flat links. If it shares them, the offset grows.
- **Fault switch.** The cell requires that ground stays connected with the patch sleeves. After the move that
  connection is the flat link. An open latch with a patch cable inserted leaves the input floating; no damage
  path was found.
- **ESD.** The patch-cable side of each fault switch now includes 50 mm of cable and tracks on two boards before
  the protected pin. No clamp exists at the jack. The effect is unknown.

## Table per tie

Columns: "Beside" is the position on each side (gnd covers a ground or an unused position tied to AGND);
"Two away" is the nearest signal beyond that. Electrical figures are those of the tie's kind in the table above.
Cable length is 50.0 mm for L01 to L07 and assumed 50.0 mm for L08.

| Link | Pos | Tie | Kind | Hardware | Beside | Two away (class) | Finding | Verdict |
| --- | ---: | --- | --- | --- | --- | --- | --- | --- |
| L01 | 1 | M4A/SUM_TIP | jack output | J1106.T | edge / gnd | M4A/C2169e5_LED_K (ANALOGUE) | outer position | change: position |
| L02 | 15 | M4A/3_TIP | jack input | J1103.T | gnd / gnd | A02/REF5 (PRECISION); E3/C8c002f_LED_A (ANALOGUE) | precision line and LED net two away | change: position |
| L02 | 29 | M4A/4_TIP | jack input | J1104.T | gnd / gnd | E3/Cae74f8_LED_K (ANALOGUE); A02/REFN5 (PRECISION) | LED net and precision line two away | change: position |
| L03 | 9 | M4A/1_TIP | jack input | J1101.T | gnd / gnd | M4A/C320656_LED_K; M4A/Cd59875_LED_A (ANALOGUE) | LED nets two away on both sides | change: position |
| L03 | 13 | M4A/2_TIP | jack input | J1102.T | gnd / gnd | M4A/Cd59875_LED_A (ANALOGUE); M4A/ATTEN_TIP | LED net two away | change: position |
| L03 | 15 | M4A/ATTEN_TIP | jack input | J1105.T | gnd / gnd | M4A/2_TIP; M4B/4_TIP | none | acceptable |
| L03 | 17 | M4B/4_TIP | jack input | J1204.T | gnd / gnd | M4A/ATTEN_TIP; M4A/Cd59875_LED_K (ANALOGUE) | LED net two away | change: position |
| L03 | 33 | M4A/C412fd1_LED_A | magnitude LED | D1101.2 | gnd / own pair | E2/RISE_BUFFER (ANALOGUE) | standard note; analogue line two away | change: ruling and position |
| L03 | 34 | M4A/C412fd1_LED_K | magnitude LED | D1101.1 | own pair / gnd | M4A/C93bba0_LED_A | standard note | change: ruling |
| L03 | 36 | M4A/C93bba0_LED_A | magnitude LED | D1102.2 | gnd / own pair | M4A/C412fd1_LED_K | standard note | change: ruling |
| L03 | 37 | M4A/C93bba0_LED_K | magnitude LED | D1102.1 | own pair / gnd | M4B/3_TIP (jack input) | standard note; jack input two away | change: ruling and position |
| L03 | 39 | M4B/3_TIP | jack input | J1203.T | gnd / gnd | M4A/C93bba0_LED_K | LED net two away | change: position |
| L04 | 25 | M4A/C8321d8_LED_A | clip LED | D11061.2 | gnd / own pair | E2/BIP_CORE (ANALOGUE) | analogue line two away | change: position |
| L04 | 26 | M4A/C8321d8_CLIP_N | clip LED | D11061.1 | own pair / gnd | W1/C20383d_LED_A | none; moves with its pair | acceptable |
| L04 | 28 | W1/C20383d_LED_A | magnitude LED | D1107.2 | gnd / own pair | M4A/C8321d8_CLIP_N | standard note | change: ruling |
| L04 | 29 | W1/C20383d_LED_K | magnitude LED | D1107.1 | own pair / gnd | W1/C029db8_LED_K | standard note | change: ruling |
| L04 | 31 | W1/C029db8_LED_K | magnitude LED | D1108.1 | gnd / own pair | W1/C20383d_LED_K | standard note | change: ruling |
| L04 | 32 | W1/C029db8_LED_A | magnitude LED | D1108.2 | own pair / gnd | M4B/C412fd1_LED_K | standard note | change: ruling |
| L04 | 34 | M4B/C412fd1_LED_K | magnitude LED | D1201.1 | gnd / own pair | W1/C029db8_LED_A | standard note | change: ruling |
| L04 | 35 | M4B/C412fd1_LED_A | magnitude LED | D1201.2 | own pair / gnd | M4B/C93bba0_LED_A | standard note | change: ruling |
| L04 | 37 | M4B/C93bba0_LED_A | magnitude LED | D1202.2 | gnd / own pair | M4B/C412fd1_LED_A | standard note | change: ruling |
| L04 | 38 | M4B/C93bba0_LED_K | magnitude LED | D1202.1 | own pair / gnd | M4B/SUM_TIP (output) | standard note | change: ruling |
| L04 | 40 | M4B/SUM_TIP | jack output | J1206.T | gnd / edge | M4B/C93bba0_LED_K | outer position; LED net two away | change: position |
| L05 | 1 | E5/STG_TIP | jack output | J1707.T | edge / gnd | M4B/2_TIP (jack input) | outer position; jack input two away | change: position |
| L05 | 3 | M4B/2_TIP | jack input | J1202.T | gnd / gnd | E5/STG_TIP (output); M4B/ATTEN_TIP | gate output two away | change: position |
| L05 | 5 | M4B/ATTEN_TIP | jack input | J1205.T | gnd / gnd | M4B/2_TIP; M4B/1_TIP | none | acceptable |
| L05 | 7 | M4B/1_TIP | jack input | J1201.T | gnd / gnd | M4B/ATTEN_TIP; M4A/Cf876de_LED_A (ANALOGUE) | LED net two away | change: position |
| L05 | 11 | E5/FALL_TIP | jack input | J1703.T | gnd / gnd | M4A/Cf876de_LED_A; M4A/Cf876de_LED_K (ANALOGUE) | LED nets two away on both sides | change: position |
| L05 | 15 | E5/SIG_TIP | jack input | J1701.T | gnd / gnd | M4A/Cf876de_LED_K (ANALOGUE); E5/RISE_TIP | LED net two away | change: position |
| L05 | 17 | E5/RISE_TIP | jack input | J1702.T | gnd / gnd | E5/SIG_TIP; E6/FALL_TIP | none | acceptable |
| L05 | 19 | E6/FALL_TIP | jack input | J1803.T | gnd / gnd | E5/RISE_TIP; E6/SIG_TIP | none | acceptable |
| L05 | 21 | E6/SIG_TIP | jack input | J1801.T | gnd / gnd | E6/FALL_TIP; N1/PINK_LEVEL (ANALOGUE) | none; noise level line is static | acceptable |
| L05 | 27 | E6/RISE_TIP | jack input | J1802.T | gnd / gnd | N1/WHITE_LEVEL (ANALOGUE); E3/SIG_TIP | none; noise level line is static | acceptable |
| L05 | 29 | E3/SIG_TIP | jack input | J1501.T | gnd / gnd | E6/RISE_TIP; E3/FALL_TIP | none | acceptable |
| L05 | 31 | E3/FALL_TIP | jack input | J1503.T | gnd / gnd | E3/SIG_TIP; E3/RISE_TIP | none | acceptable |
| L05 | 33 | E3/RISE_TIP | jack input | J1502.T | gnd / gnd | E3/FALL_TIP; M4B/C2169e5_LED_A | LED net two away | change: position |
| L05 | 35 | M4B/C2169e5_LED_A | magnitude LED | D1203.2 | gnd / own pair | E3/RISE_TIP (jack input) | standard note; jack input two away | change: ruling and position |
| L05 | 36 | M4B/C2169e5_LED_K | magnitude LED | D1203.1 | own pair / gnd | M4B/Cf876de_LED_A | standard note | change: ruling |
| L05 | 38 | M4B/Cf876de_LED_A | magnitude LED | D1204.2 | gnd / own pair | M4B/C2169e5_LED_K | standard note | change: ruling |
| L05 | 39 | M4B/Cf876de_LED_K | magnitude LED | D1204.1 | own pair / gnd | none | standard note | change: ruling |
| L06 | 3 | W1/BIAS_TIP | jack input | J1108.T | gnd / gnd | E4/SIG_BUFFER (ANALOGUE); W1/IN_TIP | none; buffered analogue line | acceptable |
| L06 | 5 | W1/IN_TIP | jack input | J1107.T | gnd / gnd | W1/BIAS_TIP; W1/FOLD_TIP | none | acceptable |
| L06 | 7 | W1/FOLD_TIP | jack input | J1207.T | gnd / gnd | W1/IN_TIP; E5/EOC_TIP (output) | gate output two away | change: position |
| L06 | 9 | E5/EOC_TIP | jack output | J1706.T | gnd / gnd | W1/FOLD_TIP (jack input); E5/BIP_TIP | jack input two away | change: position |
| L06 | 11 | E5/BIP_TIP | jack output | J1705.T | gnd / gnd | E5/EOC_TIP; E5/ENV_TIP | none | acceptable |
| L06 | 13 | E5/ENV_TIP | jack output | J1704.T | gnd / gnd | E5/BIP_TIP; E6/BIP_TIP | none | acceptable |
| L06 | 15 | E6/BIP_TIP | jack output | J1805.T | gnd / gnd | E5/ENV_TIP; E6/ENV_TIP | none | acceptable |
| L06 | 17 | E6/ENV_TIP | jack output | J1804.T | gnd / gnd | E6/BIP_TIP; E6/EOC_TIP | none | acceptable |
| L06 | 19 | E6/EOC_TIP | jack output | J1806.T | gnd / gnd | E6/ENV_TIP; E6/STG_TIP | none; neighbours are 998 Ω outputs | acceptable |
| L06 | 21 | E6/STG_TIP | jack output | J1807.T | gnd / gnd | E6/EOC_TIP; E3/BIP_TIP | none | acceptable |
| L06 | 23 | E3/BIP_TIP | jack output | J1505.T | gnd / gnd | E6/STG_TIP; E3/STG_TIP | driver not traced | open |
| L06 | 25 | E3/STG_TIP | jack output | J1507.T | gnd / gnd | E3/BIP_TIP; E3/ENV_TIP | driver not traced | open |
| L06 | 27 | E3/ENV_TIP | jack output | J1504.T | gnd / gnd | E3/STG_TIP; E3/EOC_TIP | none | acceptable |
| L06 | 29 | E3/EOC_TIP | jack output | J1506.T | gnd / gnd | E3/ENV_TIP; W1/OUT_TIP | driver not traced; gate edge two away from an audio output | open |
| L06 | 31 | W1/OUT_TIP | jack output | J1208.T | gnd / gnd | E3/EOC_TIP | gate edge two away, 998 Ω victim; noted | acceptable |
| L07 | 23 | M4B/C320656_LED_K | magnitude LED | D1205.1 | gnd / own pair | N1/BROWN_LEVEL (ANALOGUE) | standard note; analogue line two away | change: ruling and position |
| L07 | 24 | M4B/C320656_LED_A | magnitude LED | D1205.2 | own pair / gnd | M4B/Cd59875_LED_A | standard note | change: ruling |
| L07 | 26 | M4B/Cd59875_LED_A | magnitude LED | D1206.2 | gnd / own pair | M4B/C320656_LED_A | standard note | change: ruling |
| L07 | 27 | M4B/Cd59875_LED_K | magnitude LED | D1206.1 | own pair / gnd | M4B/C8321d8_LED_A | standard note | change: ruling |
| L07 | 29 | M4B/C8321d8_LED_A | clip LED | D12061.2 | gnd / own pair | M4B/Cd59875_LED_K | none; LED nets only | acceptable |
| L07 | 30 | M4B/C8321d8_CLIP_N | clip LED | D12061.1 | own pair / gnd | W1/Cb68133_LED_K | none; LED nets only | acceptable |
| L07 | 32 | W1/Cb68133_LED_K | magnitude LED | D1207.1 | gnd / own pair | M4B/C8321d8_CLIP_N | standard note | change: ruling |
| L07 | 33 | W1/Cb68133_LED_A | magnitude LED | D1207.2 | own pair / gnd | E5/Cae74f8_LED_A | standard note | change: ruling |
| L07 | 35 | E5/Cae74f8_LED_A | magnitude LED | D1701.2 | gnd / own pair | W1/Cb68133_LED_A | standard note | change: ruling |
| L07 | 36 | E5/Cae74f8_LED_K | magnitude LED | D1701.1 | own pair / gnd | E5/C8c002f_LED_A | standard note | change: ruling |
| L07 | 38 | E5/C8c002f_LED_A | magnitude LED | D1702.2 | gnd / own pair | E5/Cae74f8_LED_K | standard note | change: ruling |
| L07 | 39 | E5/C8c002f_LED_K | magnitude LED | D1702.1 | own pair / gnd | none | standard note | change: ruling |
| L08 | 2 | E5/C9f1934_LED_K | magnitude LED | D1703.1 | gnd / own pair | none | standard note | change: ruling |
| L08 | 3 | E5/C9f1934_LED_A | magnitude LED | D1703.2 | own pair / gnd | E6/Cae74f8_LED_A | standard note | change: ruling |
| L08 | 5 | E6/Cae74f8_LED_A | magnitude LED | D1801.2 | gnd / own pair | E5/C9f1934_LED_A | standard note | change: ruling |
| L08 | 6 | E6/Cae74f8_LED_K | magnitude LED | D1801.1 | own pair / gnd | E6/C8c002f_LED_A | standard note | change: ruling |
| L08 | 8 | E6/C8c002f_LED_A | magnitude LED | D1802.2 | gnd / own pair | E6/Cae74f8_LED_K | standard note | change: ruling |
| L08 | 9 | E6/C8c002f_LED_K | magnitude LED | D1802.1 | own pair / gnd | E6/C9f1934_LED_K | standard note | change: ruling |
| L08 | 11 | E6/C9f1934_LED_K | magnitude LED | D1803.1 | gnd / own pair | E6/C8c002f_LED_K | standard note | change: ruling |
| L08 | 12 | E6/C9f1934_LED_A | magnitude LED | D1803.2 | own pair / gnd | none | standard note | change: ruling |

## Changes asked of the allocation step

1. Rule on finding 1: way A (drivers stay on JR) or way B (recorded deviation from the `magnitude_indicator`
   note). The 14 existing JR-K LED nets fall under the same ruling.
2. Extend the neighbour term to two positions and to existing link nets: a jack input has only grounds, unused
   positions or jack inputs within two positions; LED nets, clip nets and gate outputs are kept two positions
   from jack inputs, PRECISION lines and analogue core lines.
3. No audio output on position 1 or 40.
4. Group by kind where the count allows: LED nets on L07 and L08, jack inputs together, outputs together.
5. Trace the drivers of `E3/BIP_TIP`, `E3/STG_TIP` and `E3/EOC_TIP`.
6. Confirm that JR's supply return does not use the flat links, and that every unused position is tied to AGND
   on both regenerated boards.

## Unknown

- FFC conductor capacitance, mutual capacitance, conductor resistance and contact resistance.
- Edge rates of the op-amps on gate outputs and LED bridges, and of the LM393.
- Source impedance of external patch sources; behaviour with an input unpatched.
- Which input cell variant (summing node or high impedance) each of the 22 inputs uses.
- Voltage between JR's AGND and K's AGND under load.
- ESD behaviour of a jack line that crosses a flat link before its fault switch.
- Measured LED currents.
- L08's cable length and its site on K.

## NOT RUN

- Any simulation or measurement of crosstalk, noise or ground offset: none exists for the flat links with these
  nets.
- Check of the 49 freed link nets and of the existing JR-K signals other than as neighbours of ties.
- Read of the schematic specification below cell level; cell definitions were taken from the electrical standard.
- Read of `circuit-spec-integration` rules for link crossings beyond a search of the campaign decisions.
- KiCad oracle, DRC, any generator: the review is desk only.
- `pnpm circuit:check`: no file was edited.
