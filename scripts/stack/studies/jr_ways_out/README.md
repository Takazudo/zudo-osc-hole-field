# JR ways out: circuit-move census, 10-layer scratch run and S3 move (DS-342, DS-343)

This is an unvalidated draft study. Scratch boards are not candidates, and nothing is adopted. #318 stays HOLD.

- **Brief:** `circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-ways-out-brief-20261207.md`, Revision 1.
- **Decision:** `decisions.md` row DS-342.
- **Start commit:** `caa549e9`.
- **Scratch folder:** `.circuit-cache/jr-ways-out/`.
- **Durable copies:** `/mnt/project-files/osc-fh12-variant/jr-ways-out/`.

## Stage 1d passed: S3's 75 ties need one added 40-way link; no tie is the node side of an input

DS-343 confirmed that locked hardware stays on JR and that its nets cross JR-K. The locked-part stop is withdrawn.

`s1d_ties.py` writes `s1d-ties.json`, which has one row per tie: net, hardware pin, kind, what drives it, and the parts that stay on JR or move to K.

| Instance | Jack inputs | Jack outputs | LED nets |
| --- | --- | --- | --- |
| M4A | 5 | 1 | 6 |
| M4B | 5 | 1 | 14 |
| E5 | 3 | 4 | 6 |
| E6 | 3 | 4 | 6 |
| E3 | 3 | 4 | 0 |
| W1 | 3 | 1 | 6 |
| Total (75) | 22 | 15 | 38 (19 LEDs) |

- **Jack inputs (22):** each tip goes only to a TMUX7412FRRPR S1 pin, the jack-input fault isolation switch. Its D1 leads to the input resistors, and the switch and resistors all move to K. None of the 22 is the node side of an input.
- **Jack outputs (15):** each tip goes to a 499 Ω series resistor, which moves. For 12 of them the driving amplifier pin is reached within three parts.
- **LEDs (19):**
  - 17 magnitude LEDs, white and diode-steered by BAS16 to an amplifier pin;
  - 2 red pre-level clip LEDs: a 22.1 kΩ anode resistor, and an LM393 open-collector cathode.
- **No switch contacts or pots:** JR has none.
- **Not traced:** five drivers were not reached within three parts: the two clip LED anodes (22.1 kΩ from a rail) and three E3 outputs. They are named in the JSON.

### Positions: 75 ties placed; 136 signals on the present 7 links and 8 on one added link

The placement follows these terms:

- the 49 freed link nets leave their positions unused;
- existing signals and classes stay;
- unused positions count as AGND (DS-77);
- a jack input (high impedance) has a ground on both sides and is never at position 1 or 40;
- each LED's two nets sit together, with a ground on each outer side and no audio or CV tie beside them, never at position 1 or 40;
- a jack output follows the present pattern: no signal beside it.

The neighbour audit finds no breach. The added link `JR-K-JR-L08` holds 8 LED nets; its K side and slot are not placed. One added link does not trigger the "more than one" stop.

### LED currents come from the current reports; no LED's measured current is known

| LED | Typical (mA) | Planning (mA) | Worst (mA) | Source |
| --- | --- | --- | --- | --- |
| Magnitude, white | 0.25 | 1.25 | 4.762 | `envelope.json`, `mix4_vca.json` and `wavefolder.json`; `compact-led-61.json` (worst) |
| Clip, red | 0.25 | 1.1 | — | `mix4_vca.json`: 24 V across 22.1 kΩ plus the LED |

## Stage 1 stopped for a ruling (withdrawn by DS-343): every candidate instance holds locked panel hardware

The brief's stop rule applies: "a candidate instance holds locked parts". Every JR instance, and so every candidate, holds jacks and LEDs that are in the placement lock: M4B 13, M4A 13, E5 10, E6 10, E3 10 and W1 7.

The census reads them the way stage 3 step 1 does: the panel hardware stays on JR and its nets cross JR-K ("panel ties"). Two questions need a ruling:

- Is that reading meant?
- Does a panel tie (jack tip, LED anode) count as an acceptable link signal?

No C2 inverting-node net crosses in any set, so the second stop rule does not apply.

### S3 is the only set whose held open edges exceed the 153 that gate C needs

To meet gate C (at most 140, ASSUMED) from C6's 293, 153 open edges must go.

The JR-K links today are 7 FH12-N40 links with 118 signals, 111 grounds and 51 unused positions. At the fullest present pattern of 20 signals per link, there is room for 22 more signals.

| Set | Instances | Parts moved | Locked parts left on JR | Courtyard F / B mm² | Fine pitch | Panel ties | Link nets local to K | Added link signals | Added grounds | Positions needed (of 51) | Added 40-way links | C6 open edges held (no via site / no channel) | 6b open edges held | C2/C3 rows crossing |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | M4A, M4B | 163 | 26 | 770 / 1,329 | 12 | 32 | 24 | 8 | 8 | 16 | 0 | 67 (34 / 33) | 60 | 0 |
| S2 | S1 + E5, E6 | 275 | 46 | 1,182 / 2,473 | 18 | 58 | 38 | 20 | 19 | 39 | 0 | 117 (46 / 71) | 105 | 0 |
| S3 | S2 + E3, W1 | 357 | 63 | 1,558 / 3,109 | 25 | 75 | 49 | 26 | 25 | 51 | 1 | 157 (63 / 94) | 134 | 0 |

- **No other ties:** no moved net ties to another instance or to the interface parts. Every new crossing is a panel tie.
- **K area:** K's free area on the run 2h candidate, with the 62 DS-339 slots counted, is 42,052 mm² on F and 51,906 mm² on B. That is a gross figure: the outline less the union of courtyards and slots, with no packing. S3 needs 3.7 % of it on F and 6.0 % on B.
- **How S3 was chosen:** it adds the two instances with the most C6 open edges per added link signal when added to S2. Using two is ASSUMED.

  | Candidate | C6 open edges | Added link signals | Edges per signal |
  | --- | --- | --- | --- |
  | E3 | 15 | 0 | 15 |
  | W1 | 25 | 6 | 4.2 |
  | A04 (next) | 23 | 6 | 3.8 |

- **Held edges are not a forecast:** moving a set removes its held edges from JR only if nothing else changes. The figure says nothing about routing on K, which is NOT RUN.

### Per instance

Each instance is counted alone. "Parts" excludes locked parts and FH12 lands.

| Instance | Parts | Locked | Courtyard F / B mm² | Fine pitch | Panel ties | Link nets local to K | Added link signals | 6b open edges | C6 open edges |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A01 | 52 | 7 | 304 / 355 | 3 | 11 | 5 | 6 | 11 | 9 |
| A02 | 52 | 7 | 240 / 419 | 3 | 11 | 5 | 6 | 12 | 12 |
| A03 | 52 | 7 | 265 / 394 | 3 | 11 | 5 | 6 | 19 | 15 |
| A04 | 52 | 7 | 330 / 329 | 3 | 11 | 5 | 6 | 19 | 23 |
| A05 | 52 | 7 | 312 / 347 | 3 | 11 | 5 | 6 | 12 | 9 |
| A06 | 52 | 7 | 193 / 466 | 3 | 11 | 5 | 6 | 14 | 16 |
| E1 | 56 | 10 | 139 / 638 | 3 | 13 | 7 | 6 | 14 | 9 |
| E2 | 56 | 10 | 202 / 575 | 3 | 13 | 7 | 6 | 16 | 17 |
| E3 | 35 | 10 | 169 / 241 | 4 | 7 | 7 | 0 | 13 | 15 |
| E4 | 56 | 10 | 209 / 569 | 3 | 13 | 7 | 6 | 18 | 12 |
| E5 | 56 | 10 | 193 / 585 | 3 | 13 | 7 | 6 | 19 | 21 |
| E6 | 56 | 10 | 219 / 559 | 3 | 13 | 7 | 6 | 26 | 29 |
| M4A | 70 | 13 | 353 / 539 | 6 | 12 | 11 | 1 | 22 | 26 |
| M4B | 93 | 13 | 417 / 790 | 6 | 20 | 13 | 7 | 38 | 41 |
| N1 | 11 | 4 | 118 / 87 | 0 | 4 | 4 | 0 | 1 | 0 |
| W1 | 47 | 7 | 208 / 395 | 3 | 10 | 4 | 6 | 16 | 25 |

The brief counts 17 instances. The record holds 16 circuit sheets (`jack_split.right_instances`); the interface sheets and the 7 FH12 lands make up the rest and always stay.

The rule is in `s1a_census.py`, with records in `s1a-census.json`; that file lists every tie and every freed net by source name.

### Option 2 can gain up to about 4,390 mm² of gross area, all of it conditional on PROPOSAL carrier and clip geometry (#65)

JR today is 136.5 × 144 mm, or 19,656 mm².

| Edge | What lies beyond (distance) | Gain |
| --- | --- | --- |
| Left (x 177.5) | JL in the same plane at 1.0 mm (seam gap); the carrier lip and cradle overlap the edge | none |
| Right (x 314) | Clip border at 1.0 mm; P and EL edges at x 317 (3.0 mm); panel edge at 4.0 mm; enclosure wall at 6.0 mm; supports at x 311.5 stay | 144 mm² inside the clip border; 432 mm² to x 317 |
| Top (y 20) | Rear cross member at y 17 to 19, against the B face; clip border at y 3 (17 mm); panel edge at 20 mm; no board or panel hardware in the plane | up to 2,320.5 mm²; the 2 mm strip over the cross member takes no B-side part |
| Bottom (y 164) | Cross member at y 165 to 167, against the B face; EL in front from y 164 over x 210 to 317 (F-side parts at most 5.4 mm tall); P from y 176 (0.2 mm behind the JR plane); P hardware row at y 185 | up to 1,638 mm²; the bodies of P hardware near y 176 are NOT RUN |

The rule is in `s1b_edges.py`, with records in `s1b-edges.json`.

### The capture allows 10 layers and 2 oz copper on outer and inner layers, but states no 10-layer stack-up or minimum thickness

`s1c_capture.py` quotes the rows from the owner's capture: archive `abbf2c1e…` and page `dd1c1999…`, both hashes checked. Records are in `s1c-capture.json`.

**Stated:**

- **Layers:** 1 to 32.
- **FR4 thickness:** 0.4, 0.6, 0.8, 1.0, 1.2, 1.6 or 2.0 mm, with 2.5 mm and up only for 12 layers and more; tolerance ±10 %.
- **Copper:** multilayer outer 1 or 2 oz; inner 0.5, 1 or 2 oz, with 0.5 oz the default.
- **Track and space at 2 oz, multilayer:** 0.15 / 0.15 mm.
- **Holes and vias:**
  - minimum via 0.15/0.25 mm (preferred minimum hole 0.2 mm);
  - PTH annular ring at 2 oz 0.254 mm;
  - inner via hole to copper 0.2 mm, and inner PTH hole to copper 0.3 mm.
- **Soldermask bridge at 2 oz:** 0.20 mm pad spacing.
- **Via-in-pad fill:** the default for 6 layers and above.
- **FAQ:** stack-up review is recommended above 10 layers.

**Not stated (owner questions):**

- a 10-layer stack-up, and whether it is built at 1.6 mm with 2 oz on outer and inner layers;
- the smallest finished thickness for 10 layers, and for 10 layers with 2 oz inner copper;
- the drill aspect-ratio limit;
- whether 0.15/0.15 mm at 2 oz holds on inner layers;
- the 10-layer price and lead time;
- the effect of the default via-in-pad fill on 0.6/0.3 mm vias.

## Gate L failed: stage 2 ends at 211 refilled open edges after class 9 (gate 140); the swap pass is NOT RUN

A container restart at about 08:58 UTC killed the run during the swap pass. By manager decision, stage 2 closes at the class 9 figure and the swap pass is not re-run. In C6 the swap pass took 305 to 293.

| Step | Result |
| --- | --- |
| Ten-layer copy (`s10_make.py`) | PASS: footprints, pads, nets, outline, tracks and zones unchanged; thickness entry 1.6 mm, not modelled |
| Start DRC | 0 errors, parity 0 |
| Classes 1 to 9 | 0 DRC errors, parity 0 and FH12 clearance 0 after every class; earlier copper unchanged; 8,143 s wall |
| Native open edges after class 9 (board as saved) | 339 |
| Refilled open edges after class 9 (final count) | 211 (no via site 128, no channel 83); C6 on 8 layers: 305 (135, 170) after class 9, 293 final |
| Worst regions | M4A 25, M4B 22, E6 19, A04 18, no region 17 |
| Swap pass and final stage 3 | NOT RUN: killed by the container restart; not re-run by manager decision |
| Gate L (at most 140, ASSUMED) | FAILED: 211 |

The board after class 9 survived: `.circuit-cache/jr-ways-out/l10/route/stage2/board-after-9.kicad_pcb`, sha256 `1189e8c7…534bb9`. It equals `board-stage2.kicad_pcb` in the run's hash list.

### Ten layers cut no-channel edges by half; no-via-site edges barely moved

- **No channel:** 83 against 170 after class 9 on 8 layers.
- **No via site:** 128 against 135. Two added signal layers do not give a pin a via site.

### Method (`apply_changes.py`, 10 edits, all "ruled method change (DS-342)"; "other" empty)

- **Copied scripts:** the scripts of `jr_relief_cap` at `b6ee8b42`, under the copy rule `jr-relief-cap` to `jr-ways-out`.
- **10l branch:**
  - signals on F.Cu, In2.Cu, In3.Cu, In6.Cu, In7.Cu, In8.Cu and B.Cu;
  - the AGND (In1.Cu), −12V (In4.Cu) and +12V (In5.Cu) planes are kept;
  - the link cost of In7.Cu and In8.Cu equals In6.Cu's (2.0, ASSUMED).
- **Layer-count lookups:** these now cover 10 layers.
- **Pictures:** they cover the two new layers.
- **Neck-down areas:** they stay on F.Cu, B.Cu, In2.Cu and In3.Cu, as In6.Cu did on 8 layers.
- **In-pad rung:** on (`JRD_INPAD=1`).
- **Rule file:** the placement is run D's, made under the DS-341 rule.

### Launches before this run

| Launch | Result | Cost | Log |
| --- | --- | --- | --- |
| First | The Docker daemon was down. The pinned image was still present; `dockerd` was restarted. | 4 s | `logs/l10-docker-down.log` |
| Second | Stopped at the project-file check: `pcbnew` saved the copy without the net classes, because the input lay outside the project folder. The input now sits beside a copy of its project file, as `s2_apply.sh` does. | 27 s | `logs/l10-project-file.log` |

Each relaunch recreates its folders.

## Gate C passed narrowly: stage 3 (S3 moved to K) ends at 139 refilled open edges (gate 140, ASSUMED); S2 does not follow (139 > 100)

Parity is against a scratch netlist with the set removed. Two class 1 and 2 shortfalls are accepted under manager rulings for this measurement run, which are not DS rows (below). Records are in `s3m/`; the figures come from `s3m/s3m-report.json`.

| Step | Result |
| --- | --- |
| Classes 1 to 9 | 0 DRC errors and scratch-netlist parity 0 after every class; earlier copper unchanged |
| Class 1 | 319 of 320 lands (J701901.24 accepted) |
| Class 2 | 110 links; 109 of 110 plane vias (C7421-U7406 accepted) |
| Class 6 | 659 of 749 signal pins sited: 90 unsited, against 161 on C4 |
| Class 7 | 122 of 182 connections completed (budget 55, no channel 5) |
| Class 9 | 918 of 1,155 completed (budget 29, no channel 208) |
| Refilled open edges after class 9 | 144 (no via site 69, no channel 75) |
| Swap pass | 5 swaps kept, each closing one edge; 144 to 139; no safety stop |
| Final refill DRC | 0 errors; scratch-netlist parity 0; 0 footprints moved, missing or added; 0 locked or FH12 parts moved |
| Final refilled open edges | 139 (no via site 68, no channel 71) |
| Wall time | 19,814 s of the 21,600 s budget (the stopped first launch is not counted) |

The final board is `.circuit-cache/jr-ways-out/s3m/trial/swap/stage2/board-after-swap.kicad_pcb`, sha256 `6a9ccb11…`.

### 157 edges went with the moved instances; the ties add 26; the remaining 11 regions fell from 136 to 110

| Part of the count | Edges |
| --- | --- |
| Edges of the removed instances on C6 (gone) | 157 (no via site 63, no channel 94): M4B 41, E6 29, M4A 26, W1 25, E5 21, E3 15 |
| New tie edges | 26 (no channel 23, no via site 3) |
| Edges on locked S3 hardware, not on a tie net | 3 (M4A) |
| Remaining 11 regions | 110 against 136 on C6 (−26) |

- **Ties completed:** 49 of 75 tie nets end with no open edge; class 7 completed 43 of 75. For the earlier link nets kept as links: 50 of 69 with no open edge, and class 7 completed 79 of 107 connections.
- **Tagged edges:**
  - "tie land without escape" (J701901.24): 1 open edge; class 7 did not route it.
  - "plane via without site" (C7421.1): 1 open edge, in A04.
- **Margin:** gate C passed by 1 edge, and the gate is ASSUMED.

## Stage 4: S3 moved to K comes out lowest of the three runs, but only with 6 instances on K, and on an assumed gate

| Run | Layers | Placement | Refilled open edges after class 9 | Final | No via site | No channel | Gate (140, ASSUMED) |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C6 | 8 | C4 (run D, in-pad rung) | 305 | 293 | 132 | 161 | B failed |
| Stage 2 | 10 | C4 | 211 | 211 (swap NOT RUN) | 128 | 83 | L failed |
| Stage 3 | 8 | S3 removed, level 2 re-placed | 144 | 139 | 68 | 71 | C passed |

- **Ten layers:** cut no-channel edges (170 to 83 after class 9) but left no-via-site edges nearly unchanged (135 to 128).
- **S3 move:** cut both kinds. Most of the gain is the 157 edges that left with the instances. The remaining regions fell by 26, and the ties added 26 back.
- **Not counted here:** K's placement and routing load of the 357 moved parts is NOT RUN by design, so the S3 figure leaves out K's side.

## Stage 3 stopped at class 2 before the shortfall ruling: one M1 plane via, C7421-U7406 (−12V, A04), had no site

The relaunch under the ruling below passed class 1 (319 of 320 lands, J701901.24 allowed). Class 2 then routed all 110 M1 links but placed 109 of 110 plane vias. The base rule "class 1 or 2 incomplete" is a STOP. Records: `s3m/rec-2-m1.json`, `s3m/drc-2-summary.json`, `s3m/parity-2.json`, `s3m/s3m-run-2.log`.

| Item | Result |
| --- | --- |
| Class 1 (relaunch) | 319 of 320 lands, as before; 0 DRC errors; scratch-netlist parity 0; 2,711 s |
| Class 2 | 110 of 110 links; 109 of 110 plane vias; 0 DRC errors; scratch-netlist parity 0; 55 s |
| The failed via | C7421.1 to the −12V plane: no path for the plane fan-out. C7421 and U7406 are unmoved and their pair is the same as on C4. |
| What differs from C4 | R7427 (A04) moved −0.25 mm in y in run D's re-placement. With S3 removed, this run's re-placement left R7427 at its base seat, 0.25 mm closer to C7421.1. |
| Wall time | 2,766 s of the 6 h budget |

### Manager ruling for the stage 3 measurement run (not a DS row): 109 of 110 plane vias accepted; class 1 or 2 shortfalls of 3 items or fewer accepted

- **This via:** C7421.1 to the −12V plane is accepted as missing. Its connection counts as an open edge tagged "plane via without site".
- **Likely cause:** the R7427 seat difference against run D.
- **Later shortfalls:** a class 1 or 2 shortfall of 3 items or fewer is accepted, and each item is tagged and counted the same way. A shortfall of more than 3 is still a STOP. This covers the J701901.24 ruling below.
- **How it applies:** `JRW_SHORT_MAX=3` (five `apply_changes.py` edits of class "manager ruling (stage 3 measurement run)"; unset, the check is unchanged). Each shortfall is listed in `shortfall-N-<class>.json`, and `s3m_report.py` tags the final open edges at its pads.
- **Budget:** the run resumes at class 2. The class 1 re-run and the stopped class 2 count; the first stopped launch does not.

### Class 1 stopped first: one tie land, J701901 position 24, has no escape (319 of 320 lands)

The base rule "classes 1 or 2 incomplete" is a STOP, so the run ends at class 1 and waits for a ruling. Records: `s3m/rec-1-escapes.json`, `s3m/drc-1-summary.json`, `s3m/parity-1.json`, `s3m/s3m-run-1.log`.

| Item | Result |
| --- | --- |
| Lands escaped | 319 of 320: signal 143 of 144, AGND 176 of 176; stub-end vias 143 |
| The failed land | J701901.24: the M4B magnitude LED anode tie (`/M4B/C320656_LED_A`), an unused AGND position on C4 |
| Why it failed | inward: the escapes of its neighbours block it; outward: pad D7113.2 (an A01 part, not moved by the re-placement) blocks the track at 1.15 mm |
| J702001 | all 40 lands escaped |
| DRC after class 1 | 0 errors; scratch-netlist parity 0 (native 279, all planned) |
| Wall time | 2,837 s; class 1 took 47 min against about 12 min on C4 |

### Manager ruling for the stage 3 measurement run (not a DS row): class 1 completeness relaxed for one tie land, J701901.24

- **What it allows:** J701901.24 stays a bare land, and class 7 tries to route the tie from it. In the final count, an open edge at that land is tagged "tie land without escape".
- **How it applies:** first `JRW_C1_ALLOW=J701901.24`; this was replaced by the general shortfall rule above, which covers it. Every other stop rule is unchanged.
- **Real allocation:** this LED pair would move to positions with a free outward escape.
- **Budget:** the relaunch runs class 1 again from the start board. The 2,837 s of the stopped launch are not counted in the 6 h budget.

## Stage 3 preparation: the S3-removed board starts with 0 DRC errors and 0 scratch-netlist parity items

`s3m_prep.sh` made the start board; `s3m_run.sh` runs detached on the heavy slot, resumable per class after the restart. Records are in `s3m/prep/`.

| Step | Result |
| --- | --- |
| Plan (`s3m_plan.py`) | 357 parts removed, 63 locked parts kept, 75 ties each on one land, 79 lands of the present links change net |
| Removal and added link (`s3m_make.py`) | PASS: every other footprint keeps its pose, only planned lands change net, J702001 is the only new footprint, zones and outline unchanged |
| Removed base DRC | 14 errors, the base's 14 FH12 keep-out items (item nets left out of the comparison); 0 new |
| Re-placement (level 2, run D's settings) | 95 parts moved, 2 face changes; 62 parts without a seat (envelope 19, offset 43); 0 new DRC errors; 116 s |
| Start board (`s1_prep_edit.py`, `s8_ns5.py`) | 0 DRC errors; scratch-netlist parity 0 |
| Stage 0 (`s3m_st0.py`) | 320 lands, 144 signal lands (all link nets, ties included), 110 M1 pairs, 39 M2 sets, 10 instances |

### J702001 sits at (408.0, 87.25) on B.Cu, the legal site nearest the eight LED pads its ties reach

- **What it is:** a copy of J701301 (FH12-40S-0.5SH, B.Cu, the same orientation), moved only. It carries link JR-K-JR-L08.
- **Why there:** among legal sites on a 0.25 mm grid, it has the smallest sum of land-to-pad distances to D1703, D1801, D1802 and D1803: 103.9 mm. The farthest land is 20.6 mm away.
- **Legal means:** courtyard inside the outline, pads 0.5 mm inside it, no courtyard overlap, no pad within 0.25 mm of another pad, no other pad in its courtyard, and no keep-out on B.Cu.
- **K side:** the mating K connector and its slot are listed, not placed.

### Parity is against a scratch netlist with the set removed

- **Why:** the DRC compares the board with the unchanged JR schematic, which still holds S3.
- **The gate:** `s3m_parity.py` passes a parity item only when it is a planned difference: a removed part's "missing footprint", a planned land's "net conflict" on its planned net, or J702001's "extra footprint". Every other item stops the run, as does a planned difference that is missing.
- **The report's limit:** the native report lists at most 199 items of a type, so 158 of the 357 "missing footprint" items are not listed. The make record's board comparison covers them: every other footprint and pad net is unchanged against the base, whose parity is 0.

### Method changes for stage 3 (`apply_changes.py`, 6 edits, all "ruled method change (DS-343)")

They were applied after stage 2 was closed.

- **Gate:** with `JRW_PARITY_PLAN` set, the parity half of the class gate (`s2_run.sh`, `s2b_run.sh`) is `s3m_parity.py`. DRC errors must still be 0. Unset, the gate is unchanged.
- **Completeness counts:** classes 1 and 2 read their counts (lands, signal vias, M1 pairs) from the stage 0 record. On an unchanged board these are 280, 118 and 194, as before.
- **Ties:** the 75 ties are link nets in stage 0, so class 7 routes them. No script change was needed for that.
- **In-pad rung:** on, as C4.

## NOT RUN

| Item | Reason |
| --- | --- |
| Stage 2 swap pass and final stage 3 | killed by the 08:58 UTC container restart; not re-run (manager decision) |
| S2 after S3 | not eligible: S3 ends at 139, above 100 (ASSUMED) |
| Signal level, crosstalk, noise and cable effects of ties; LED current return paths on K | NOT RUN by design (Addendum 1) |
| K placement of the 357 moved parts and K's routing load | NOT RUN by design (Addendum 1) |
| Routing on K, K placement, K outline or slot edits, JL, P, a new board | NOT RUN by design (DS-342) |
| Partition input, definitions, generated boards and pages | NOT RUN by design |
| Electrical effect of moved nets and panel ties on flat links; 10-layer impedance or thermal figures | NOT RUN by design |
| Packing of moved parts into K's free area | the area comparison is gross |
| Bodies of P hardware near the bottom edge; installed carrier and clip fit | #65, not in the records |
| Any quote, order, fabricator contact or fabrication file | never |
