# Link net allocation candidate (DS-282 (c) step 1, DS-248 (d); revised under DS-284)

This study writes a candidate net allocation for the 62 flat links. It works from the current netlists and changes no
connector size, count or site. Its status:

- `design/stack/geometry/links/link-gate.json` (SHA-256 `793b7f19…54c9d`) is read and not rewritten. It is rewritten
  with the FH12 source task.
- Every board is an unvalidated draft, and nothing is adopted. #318 stays HOLD.
- All limits are ASSUMED.
- No file under `design/`, `boards/` or `footprints/` is written.

## DS-284 revision: the 18 EL nets return to their P positions, and only the 4 SUB_SEL positions stay spares

`link-net-allocation-candidate.json` is now written by `run_284c.sh` (switch `LNA_RUN=1`), which runs `alloc_282.py`
in mode `el-pass-through`. DS-284 keeps the EL pass-through through P (DS-14, DS-17, DS-28, DS-39) and withdraws the
DS-282 reading below that the 18 nets left P.

- The 18 positions on P-K-P-L01.01.02 (6), L01.02.01 (3) and L03.01 (9) hold their link-gate nets again: 12
  `NOT_FALL` / `NOT_RISE` and 6 `ENV_BUFFER`. Each carries `pass_through: "P pass-through (EL to K via P, DS-14),
  waiting for source"` and is listed under `el_pass_through_via_P`.
- P-K-P-L08 positions 26, 27, 29 and 30 stay spares (`O2:SUB_SEL_A`, `O2:SUB_SEL_B`, `O4:SUB_SEL_A`,
  `O4:SUB_SEL_B`). The candidate has 4 spares and 22 changed positions (18 marked, 4 spares).

### The 18 nets are checked as a "through P" class against EL, K and the stack pin maps, not against P

The nets are on EL and K and not on P's netlist, so they cannot pass P's own crossing rule (brief recheck N4). The
revision adds the class "on K and on EL, carried through P":

- The class is the set of nets on both the EL (`osc-stage-optical`) and K schematic netlists, minus rails. The run now
  exports EL's netlist with the others.
- `through_P_check` compares that set with the signal entries of the pin maps of `P-K-E1`..`P-K-E6` and
  `EL-P-E1`..`EL-P-E6` in `design/stack/geometry/stack-candidate.json`, and with the nets held on the P links. All
  four sets are the same 18 nets, every site's three signals are on EL and K, and no net is on P's netlist. A
  disagreement would STOP the run.
- The one-position check excludes the class from P's `not_crossing` and adds a row `EL via P`: 18 nets, 18
  positions, no duplicate, none missing.

| Check | Result |
| --- | --- |
| Crossing nets with exactly one position per joint and side | all: JL 108, JR 118, P 246, O1/O3/O5 7 each, JL-P 8 on each side; EL via P 18 |
| Positions holding two nets | none |
| Through-P class against the EL and K netlists and the P-K-E / EL-P pin maps | equal (18 = 18 = 18 = 18) |
| Schematic netlists against the pad nets of the board files | agree on every crossing set |
| Rule a8 (DS-62 order) | no new diagnostic; L07, L08 and L13.01.01.01 keep link-gate's own DS-78 preference note |
| Coupling ratio of the four changed links | at or below 1.0: L01.01.02 0.865, L01.02.01 0.866, L03.01 0.978 (equal to link-gate), L08 0.829 |
| Sizes, counts, sites | equal to `link-gate.json` and `link-resite-run2e.json` |
| All 62 links with the allocation | 6 fail, all net-only: the 3 P links (P pass-through) and the 3 JL-P links (K pass-through), all waiting for source |
| Existing link tests (`test_links*.py`, 105) | pass |

- In the link check, `link_check_alloc.py` now relabels the net-only cause of a pass-through position as "P
  pass-through (EL to K via P, DS-14), waiting for source (net on EL and K, not on the current P board)" and lists
  the 3 links under `summary.p_pass_through_waiting_for_source`. It writes the gate path relative to the repository.
- Two runs into `.circuit-cache/link-net-alloc/run284` match on all 15 files. The fixed inputs (link-gate,
  `stack-candidate.json`, the run 2e and DS-269 re-site records, K run 2h) are unchanged after the run.
- Mode `ds282` still gives the DS-282 candidate. The only differences are the longer rule text and the new zero
  counter `el_pass_through_positions`.

## DS-282 record (superseded by DS-284 for the 18 EL nets)

### No STOP: the four P links have no net-only failure, and the three JL-P links wait for the K pass-through source

The candidate is `link-net-allocation-candidate.json` (`alloc_282.py`). It changes 22 positions, and each becomes a
labelled spare. No net needs a new position.

| Check | Result |
| --- | --- |
| Crossing nets with exactly one position per joint and side | all: JL 108, JR 118, P 246, O1/O3/O5 7 each, JL-P 8 on each side |
| Positions holding two nets | none |
| Schematic netlists against the pad nets of the board files | agree on every crossing set |
| Rule a8 (DS-62 order) | no new diagnostic; L07, L08 and L13.01.01.01 keep link-gate's own DS-78 preference note |
| Coupling ratio of the four changed links | at or below 1.0 (L01.01.02 has no signal left) |
| Sizes, counts, sites | equal to `link-gate.json` and `link-resite-run2e.json` |
| All 62 links with the allocation | 3 fail, all net-only: the JL-P links |
| Existing link tests | pass |

The last row uses the DS-249 check (`link_check_alloc.py`) on K run 2h with the DS-282 JL, JR and P candidates.

The existing link tests are `test_links.py` (101), `test_links_gate_fixes.py`, `links_gate_c6_test.py`,
`test_link_clusters_stable.py`, `test_c6_rebind.py`, `test_slot_holds.py` and `test_link_electrical.py` (57). The last
needs SciPy, which is in the study virtual environment.

#### The 18 envelope nets were read as leaving P (withdrawn by DS-284)

**DS-283 correction:** the netlist reading below is incomplete. All 18 nets also end on EL (`osc-stage-optical`). The
links carried them as an EL pass-through through P (DS-14, `66cb1539`), which P's source does not hold yet. The
positions return to the design authority. See `p-not-fall-rise-history.md`.

| Link | Position: was | Where the net ends now |
| --- | --- | --- |
| P-K-P-L01.01.02 | 1: /E5/ENV_BUFFER, 5: /E6/ENV_BUFFER | K and JR; carried on JR-K-JR-L06 positions 5 and 19 |
| P-K-P-L01.01.02 | 3, 11: /E5/NOT_FALL, NOT_RISE; 7, 9: /E6/NOT_RISE, NOT_FALL | K only |
| P-K-P-L01.02.01 | 1: /E4/ENV_BUFFER | K and JR; carried on JR-K-JR-L03 position 23 |
| P-K-P-L01.02.01 | 5, 14: /E4/NOT_FALL, NOT_RISE | K only |
| P-K-P-L03.01 | 1: /E1/ENV_BUFFER, 7: /E2/ENV_BUFFER, 13: /E3/ENV_BUFFER | K and JR; carried on JR-K-JR-L04 positions 13 and 3, JR-K-JR-L03 position 9 |
| P-K-P-L03.01 | 5, 26: /E1/NOT_FALL, NOT_RISE; 9, 11: /E2; 15, 17: /E3 | K only |

- Each position is now a spare labelled with the net it held, for example `spare: was /E5/NOT_FALL`.
- **P-K-P-L01.01.02 carries no signal now.** It keeps its 14-circuit size and site, because the brief changes no size,
  count or site. Whether to keep it is a question for the source task.

#### SUB_SEL_A and SUB_SEL_B on L08 become labelled spares

P-K-P-L08 positions 26, 27, 29 and 30 become `spare: O2:SUB_SEL_A`, `spare: O2:SUB_SEL_B`, `spare: O4:SUB_SEL_A` and
`spare: O4:SUB_SEL_B` (DS-248 (d)).

#### The 8 JL-to-P nets are K pass-through pairs, 123 mm and 151 mm apart on K

| Net | JL-P-K-JL-L01 position | P link, position | K site distance |
| --- | --- | --- | --- |
| /H1/SLEW_BUFFERED | 1 | L01.01.01.01, 1 | 123.0 mm |
| /X1/A_BUFFER | 3 | L01.01.01.01, 3 | 123.0 mm |
| /X1/B_BUFFER | 5 | L01.01.01.01, 5 | 123.0 mm |
| /H2/SLEW_BUFFERED | 15 | L01.01.01.01, 7 | 123.0 mm |
| /X1/SELECTOR_REMOTE | 7 | L01.01.01.02, 1 | 151.3 mm |
| /X2/A_BUFFER | 9 | L01.01.01.02, 7 | 151.3 mm |
| /X2/B_BUFFER | 11 | L01.01.01.02, 3 | 151.3 mm |
| /X2/SELECTOR_REMOTE | 13 | L01.01.01.02, 5 | 151.3 mm |

- The K connector centres are (38.05, 138.0) for the JL link, (57.0, 259.55) for L01.01.01.01 and (74.0, 284.95) for
  L01.01.01.02. These are panel coordinates from the record.
- Each pair is marked "waiting for K pass-through source (FH12 source task)". K is not changed here.

#### Terms are this study's reading of DS-282 (c), stated for review

- **Current netlists.** These are the schematic netlists exported by the pinned oracle for JL, JR, P (routed draft),
  K (osc-core), O1, O3 and O5. They are cross-checked against the pad nets of the board files that the links meet.
- **One position.** "Exactly one position" holds per joint and per side. A JL-P net has one position on the JL link
  and one on the P link. An OSC_OCT net has one position on each octave link.
- **Rule a8.** The rule passes when it adds no diagnostic beyond link-gate's own for that link. The DS-78 note on
  L07, L08 and L13.01.01.01 is in link-gate already.
- **K sites.** K sites come from the DS-269 re-site record where it holds the link, otherwise from `link-gate.json`.
- **Spares.** A spare counts as an unused position in the order and coupling checks: it is tied to AGND, as DS-77
  rules for unused positions.

### The two DS-282 runs are byte-identical

- `run_282c.sh` (switch `LNA_RUN=1`) writes to `.circuit-cache/link-net-alloc/run282`.
- `run282` and `run282-b` match on all 14 files. The netlists' export date is blanked so that the runs can match.
- The fixed inputs (link-gate, the run 2e and DS-269 re-site records, K run 2h) are unchanged after the run.

## NOT RUN

- The rigid EL-to-P joint parts: no symbol, footprint, partition entry or owner bundle exists (stage 0 report).
- The FH12 source task: FH12 parts and K pass-through nets in the schematic sources.
- FH12 footprints and the pad-level pin check.
- The re-check of all 62 links (step 7), routing and physical fit.
