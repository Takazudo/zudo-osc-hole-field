# Review: MC04 K re-placement brief, Revision 2 — admit after seven corrections

2026-11-29. Independent review, read-only. Brief `mc04-k-replace-brief-20261129.md`, SHA-256
`22882cd8f8a76166e318c87256db354f09607dd3ca3201560cdadc2ea8992602`, read at `83f20b96`; decisions read at
`90621957` (DS-235 to DS-240). zudo-pd read with `git show` at `3a55b4c5`; its checkout was not touched.

**Verdict: ADMIT WITH CORRECTIONS.** Findings 1 to 7 go in before the run; finding 8 is a list of short edits.

Nothing was run: no generator, no oracle call, no DRC. Counts are text reads of the board and the netlist.
All 15 repository input hashes in the brief's table still match.

## The brief's facts hold, with two exceptions

| Claim | Result |
| --- | --- |
| 4069 footprints, 2015 F / 2054 B, 461 locked (204 + 196 + 18 + 4 + 39) | confirmed |
| 196 GH (123 / 10 / 63), 329 SOIC-14, 100 TC33X, 1844 R0603, 938 C0603 | confirmed |
| 31 functions, 64 named groups | confirmed: 31 region families; `Block` has 41 values, 10 of them `INTERFACES_K…` |
| 3865 parts carry `FootprintOriginMm`; `candidate_centres()` does not run for them | confirmed: `place.py:226-235` takes the source branch; the search is at `:247` |
| Poses come from the floorplan via `jack_locality.nearest` | confirmed: `jack_locality.py:37`, `partition35_floorplan.py:21,352`, `k_block_poses.py:26,54,132` |
| Outline minus (100, 50); 85 464 mm² per face; cut-out 10 974 mm² | confirmed: Edge.Cuts 104,58 to 414,342 with the step at 358,296 |
| L05 to L08 wholly inside; L02 slot and L03 connector cross; L01 outside | confirmed |
| `SLV-U1` (74, 28), `K-SUP-1` (6.5, 10.5), 12 service holes inside | confirmed; 239 footprints stand there today |
| Owner's box x 6 to 141, y 14 to 93 | confirmed from the screenshot: x 6 to 141, y 15 to 92 |
| Depth 28.4 − 19.6 = 8.8 mm; 18 − 14.2 = 3.8 mm | arithmetic confirmed; incomplete (finding 6) |
| B20 110 × 85, 282 front / 26 back, J6/J7 at (7, 48), (7, 61); P 27 × 40; USB at y ≈ 25.5 | confirmed |
| "The opening is 2.5 mm inside a flat wall" | **wrong by the record** (finding 1) |
| "owner mapping of `cluster_order()`" gives the blocks | **does not work on K** (finding 4) |

## Findings

### 1. HIGH — The cut-out is measured from K's corner, but the wall on record is 6 mm further out

Evidence: `design/partition/partition.json`, `enclosure.internal_xy_mm` = [−2, −2, 320, 300] (PROPOSAL, no case
selected). K's edge is x = 4. With the leg bases at x 4 to 120 the USB opening is at x = 6.5, **8.5 mm inside
the wall, not 2.5 mm**. Correction, replace the "Envelope" bullet:

> **Envelope, from the case wall.** The only wall on record is x = −2 (`partition.json`, PROPOSAL). The PD20
> envelope stands against it. With today's PD20 (116 × 91 mm with leg bases) that is x −2 to 114, y 5 to 96, and
> with 2 mm to K (ASSUMED) the cut-out is **x 4 to 116, y 8 to 98** (10,080 mm² per face). The final figure
> follows the PD20 change of DS-240 (see "PD20 changes"), within the limits x ≤ 120.7 and y ≤ 98.2.

Those limits keep `L02` (slot from x 120.75) and `L03` (connector with latch margin from y 98.2) untouched, so
step B has four links, not six. `JL-SUP-1` (6.5, 22.5) and `JL-SUP-2` (6.5, 80) hang JL from an "enclosure side
carrier" on this wall (`partition.json`, `supports`); list them as "carrier geometry NOT ESTABLISHED".

### 2. HIGH — The brief predates DS-240 and plans no PD20 change

DS-240 lets Board P r3 and B20 change through zudo-pd's own workflow. Conflicts 2 and 3 and Open Questions 1
and 2 are now PD20 design inputs, not owner questions. Correction, add a section "PD20 changes" after step A,
and a step A output `pd20-requirements.json` in the study directory. This task writes the list only:

> | # | Requirement on PD20, handed to zudo-pd under DS-240 | Resolves |
> | --- | --- | --- |
> | P1 | J6 and J7 move to the edge facing K's inner y edge, wire entries toward K | conflict 2; fixes H7's site |
> | P2 | No leg base or board edge stands further out than the receptacle's opening; the two wall-side leg holes move inboard or P's overhang grows by at least 2.5 mm | conflict 3 |
> | P3 | Envelope with leg bases no larger than 118 × 93 mm, and inside x ≤ 118.7, y ≤ 96.2 when set at the wall | finding 1; L02, L03 |
> | P4 | Stated maximum height on B20's back face (screw heads, through-hole tails) | finding 6 |
> | P5 | J10 and J11 (Eurorack headers) are not used by this project; whether they stay is zudo-pd's choice | outline room |
>
> K is placed against the P3 envelope, not against today's B20, so the K run does not wait for the PD20 pull
> request. Each requirement is NOT ESTABLISHED until zudo-pd records it at a new pinned commit.

Also change the scope line "No PD20 file is copied or changed" to "No PD20 file is changed by this task; PD20
changes go through zudo-pd under DS-240", and Ruling 6's power-entry text to cite P1.

### 3. HIGH — Step B will stop: none of L05 to L08 reaches K with JL fixed, and no PD20 change helps

Evidence: `link-gate.json`. JL connectors: L05 and L07 x 36.0 to 42.1, L06 84.5 to 90.6, L08 70.5 to 76.6, all
running in +x. Distance to the inner edge x = 122: 79.9, 79.9, 31.4 and 45.4 mm (6 mm less with finding 1). The
cables on record leave 10.66 or 20.66 mm spare (`search.spare_mm`). Every link misses, and the brief then stops.
The step also names "the existing link generator and its present rules": that generator writes `link-gate.json`,
which C5 holds fixed, and carries the discarded 12/12/25 mm steps (`replacement.parameters.steps`) and a 24 mm
search radius. Correction, replace the first and third bullets of step B and delete the matching STOP line:

> - The links are sited by hand in `link-resite.json` in the study directory. `links_gate.py` is not run. Only
>   the physical figures of the link record bind: slot, tail and connector sizes, 4.0 mm insertion, 2.4 mm bend
>   radius, 1.0 mm latch margin and cable length.
> - Per link, first that works: (a) a K site within a 50 or 60 mm cable; (b) a candidate JL connector site beside
>   the cut-out's inner edge with a K site opposite, recorded as a proposed JL change (no JL file written);
>   (c) a longer cable, its length and signal classes listed against `ways_out.limits_mm`.
> - (b) and (c) are reported compromises, not a STOP. Step C proceeds with the K site reserved.
> - `SLV-U1` and `K-SUP-1` go to the nearest free K site outside the cut-out; the distance moved is reported.

### 4. HIGH — The block rule leaves 982 parts without an IC and puts 131 feedback parts in the wrong block

Evidence, `schematic/boards/osc-core.net` under the rule of `place.py:112-129`. `cluster_order()` reads
`DecouplingOf`; no K part has it (0 of 3865). K's field is `Decouples` (629 parts), holding pack names, not
references. Rails are left out, so 623 bypass capacitors score nothing; 982 parts get no owner in all (also 113
resistors, 44 capacitors, 42 SOD-123, 33 SOT-23, 20 trimmers). 448 parts tie between ICs and fall to the lower
reference; 131 of the 932 parts on an op-amp inverting input land with another IC, so M2 is unmet by
construction. Correction, replace method step 2's second and third sentences:

> Ownership, first rule that applies: (1) a bypass capacitor belongs to the IC named by `decouples_ref` in
> `design/reports/io-partition.json`; (2) a part on an amplifier's inverting-input net belongs to that
> amplifier's package; (3) a part on an IC's non-inverting input or output net belongs to that IC; (4) otherwise
> the IC it shares most signal nets with, ties to the IC in the same `Island`, then the lower reference; (5) a
> part with no IC on its nets takes the owner of a part it shares a signal net with; (6) the rest go in a named
> "loose parts" row of their function. The report counts parts per rule.

### 5. HIGH — M2 names no amplifiers and no pins

The listed roles are examples; netlist roles are prefixed (`remote_buffer:R_FB`; 832 distinct). Add under M2:

> Amplifiers for M2: OPA4196IDR, OPA4197IDR, OPA4197IPWR (inverting pins 2, 6, 9, 13) and the inverting pins of
> LM13700M and LF398M from their component bundles. A section wired as a follower (298 of 680 OPA sections) has
> no M2 part. Comparators and logic are outside M2.

5.0 mm is workable: OPA inverting nodes carry 2 parts (246 nodes), 3 (100), 4 (32), 5 (2) and 6 (2: `U8110`,
`U8210` pin 9). M1 at 3.0 mm matches `scripts/partition/README.md:13`.

### 6. MEDIUM — The 8.8 mm is not all free, and B20's frame is never mapped to the panel

B20 at `3a55b4c5` has through-hole J5, J6, J7, J10, J11 with tails on its back, and the leg README puts four M3
screw heads there. JL keeps the FH12 connectors and tails of L05 to L08 on its rear face in this corner. Add:

> | On B20's back: M3 screw heads and through-hole tails | heights NOT ON RECORD (PD20 requirement P4) | zudo-pd |
> | On JL's rear here: FH12 connectors and cable tails of the re-sited links | heights NOT ON RECORD | `link-gate.json` |
>
> B20 is seen from its back in the panel frame. The executor writes the B20-to-panel transform (rotation and
> mirror) in `area-plan.json` before step B and states where the USB opening, J6 and J7 land. JL starts at
> y = 20; the strip y 8 to 20 has no board over it.

"Fits by nominal figures, NOT ESTABLISHED" is worded correctly and is not read as a fit.

### 7. MEDIUM — Two lines bring a gate back; C1 to C8 do not

C1 to C5 are physical or bookkeeping; C6 to C8 report. The gates are step B's generator rules (finding 3) and
the STOP "a must-keep is unmet", which contradicts C6. Correction:

> After three plan rounds a part is still unplaced: STOP and report it. A must-keep still unmet is listed with
> its distance under C8 and the run completes.

### 8. Short edits

| # | Sev. | Evidence | Correction text |
| --- | --- | --- | --- |
| a | MEDIUM | `partition.json`, `K_service_apertures`: one Ø2.2 latch-hook hole per K header (196), on a 17 mm grid | Ruling 3: "The `K-SERVICE` hole of each dropped header is dropped with it and listed. The eight `K-SUP` holes stay." |
| b | MEDIUM | Method step 3 gives no channel width | "Channels (ASSUMED, reported): 2 mm between rows, 5 mm between functions, a 10 mm part-free strip in front of each `K_connector`. Rows run parallel to the nearest slot's long side." |
| c | LOW | `U6101`, DIP-8, is the one unlocked through-hole part | H5: "A through-hole pad grown by 0.30 mm is an obstacle on the opposite face (`parameters.json`, `obstacle_model`)." |
| d | LOW | `decisions.md:362-363`: DS-239 and DS-240 exist | Delete the proposed DS-239 and DS-240 rows, renumber the last to DS-241, cite DS-239 and DS-240 in "Basis" |
| e | LOW | Slots are 1048.5 mm² per face, 2097 mm² over both | "about 1050 mm² per face (slots)" |
| f | LOW | DS-99: 74 to 95 °C at K's warmest place, supply outside | PD20 goal: "DS-99 predates a supply inside the case; PD20's dissipation is NOT ON RECORD and stays open." |
| g | LOW | The 65,700 mm² includes about 11,900 mm² of dropped GH headers | Step 2: "The comparison is made without the dropped headers." My estimate is about two thirds full at 1.6 |

Planes need no placement rule: In1 AGND, In3 −12 V and In4 +12 V stay as in `design/boards/osc-core.json`.

## NOT RUN by this review

Oracle queries, DRC, any generator, courtyard areas from native geometry, and any check of the JL carrier, the
case or PD20's changed geometry (no case is selected; no PD20 change exists yet).

## Re-check of Revision 3 — ADMIT, with three wording edits that need no further review

2026-11-29. Brief SHA-256 `d096ca5e6213c29642df64e963f4ec270444c625ff58af0a99295c41b6c967d4`, committed at
`363c4156`; DS-241 read at `decisions.md:364`. Read-only; nothing run.

**Verdict: ADMIT.** The run may start. The three edits below are wording; none changes the method.

### The corrections are entered as given

Spot-checked against the brief's text: the wall-referenced envelope and outline (112 × 90 = 10,080 mm², 58 + 4
links in H2), the PD20 table and `pd20-requirements.json`, hand-siting with fallbacks (a) to (c) and the deleted
STOP, the six-step ownership rule, the M2 amplifier list, the two depth rows and the transform sentence, the
must-keep STOP turned into a report, and 8a to 8g. The through-hole obstacle sits in H6 instead of H5, which
reads better. The proposed row is DS-242, correct after DS-241.

### Conflict 3's rewording is correct

With the bases at x = −2, B20's edge is at x = 1 and the opening at x = 0.5, 2.5 mm behind the wall. The
parenthesis explaining Revision 2's 8.5 mm is accurate.

### The standalone column satisfies DS-241, except that P1 names an edge in OSC terms and fixes it too early

P2 to P5 read as product changes, and P2's preferred answer (a leg or bracket part, board unchanged) is the kind
DS-241 names. No row asks for an OSC-only variant.

P1 says "the edge facing K's inner y edge". B20 is seen from its back with its USB edge on the left, so its y
axis is inverted in the panel frame, and that edge is B20's y = 0 edge (my derivation; the executor's transform
confirms it). That edge carries the pogo row P1 and TP3 to TP5 at y = 1.8 and has L7, L1 and L3 at y 6 to 7
(B20 at `3a55b4c5`). A general-purpose requirement should be stated in B20's own frame and leave zudo-pd the
choice. Correction, replace P1's first two cells and H7's value:

> | P1 | J6 and J7 leave the USB edge (B20 x = 0). They go to one of the two B20 edges that face K in this
> mounting, zudo-pd's choice: the y = 0 edge (pogo row and L1, L3, L7 are there today) or the x = 110 edge.
> Wire entries face outward | conflict 2; H7 follows the choice |
>
> | H7 | Power entry | a reserved site for the K power connector at the cut-out's inner edge that P1's choice
> faces. Until zudo-pd chooses, both are reserved: one at the inner y edge and one at the inner x edge, each
> 20 × 10 mm on both faces (ASSUMED); the unused one is released at adoption |

Ruling 6's "at the K edge those terminals face after requirement P1" then needs no change.

### The step B sentence needs its source and its limit

"A JL connector site change is allowed as a proposal (manager ruling)" cites a ruling with no decision row. It
is not in conflict with project rule 1 or H4, because FH12 link connectors are not lock hardware, but the brief
should say so. Correction, replace the sentence:

> A JL link-connector site change is allowed as a proposal (manager ruling relayed 2026-11-29, recorded in
> proposed row DS-242). It covers FH12 link connectors on JL's rear face only. No jack, control or other lock
> hardware moves, `placements.lock.json` stays byte-equal and no JL file is written (H4).

### One stale word

The header says "draft, uncommitted"; Revision 3 is committed at `363c4156`. Replace with "draft".

NOT RUN by this re-check: everything except file reads.
