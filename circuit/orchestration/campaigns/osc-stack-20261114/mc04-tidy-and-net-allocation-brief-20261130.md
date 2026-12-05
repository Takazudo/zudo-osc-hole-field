# Pre-routing tidy pass and link net allocation (DS-282)

Status: brief from the DS-03 design authority, recorded by the manager. Unvalidated draft; nothing adopted; #318 stays HOLD. All limits are ASSUMED.

## Tidy pass: Yes to both, as one bounded pre-routing pass; it does not block step (c)

Abutting courtyards are legal, but they leave no escape room for routing, and 0.015 mm to a locked front courtyard leaves nothing for hardware tolerance. The M2 figures are the one place where these boards are clearly looser than K.

**Pre-routing tidy pass, JL and JR, once (limits ASSUMED).** No IC moves. M2 first, gaps last.

1. **M2.** For each missed inverting-node pad that is 5 to 10 mm from its amplifier pin: move the part to the nearest free pose that brings the pad within 5.0 mm on the amplifier's face. Up to 4 small neighbours may be shoved by at most 3.0 mm each, keeping M1 and M2.
2. **M2, other face.** A pad already within 5 mm on the opposite face gets one try at a same-face pose. If none exists it stays and is named. It is not counted as met.
3. **Gaps.** For each pair of courtyards closer than 0.20 mm, nudge the smaller movable part by at most 0.5 mm to open 0.20 mm. To a locked front-face courtyard the target is 0.35 mm.
4. **P.** Step 3 only.

Acceptance: no DS-277 item fails; M1 misses at most 4 per board; M2 not lower than now; two byte-identical runs. Reported, not gated: M2 against a goal of 50 %, pairs still under 0.20 mm, gaps to locked front parts still under 0.35 mm. A miss leaves today's candidates in place.

The "M1 by via" finding (5) stays open as recorded: the 2.0 mm rule is ASSUMED and via sites are NOT RUN until routing.

## (c) Order under DS-248, and the brief for the first step

1. **Net allocation** (DS-248 (d)), brief below.
2. **FH12 source task** (step 6): FH12 parts and K pass-through nets in the schematic sources, GH harness parts removed where the links replace them. It needs its own reviewed brief.
3. **Re-check of all 62 links** (step 7), with the pad-level pin check that is NOT RUN today.
4. **Routing briefs**, one per board.

The tidy pass in (b) may run alongside step 1.

### Brief: link net allocation (limits ASSUMED)

**Purpose.** Clear the 7 net-only link failures on paper, without changing any connector size, count or site.

**Start.** `bash scripts/checks/regen-all.sh`, then `pnpm circuit:check` before and after.

**Inputs, read only.** The current board netlists; `design/stack/geometry/links/link-gate.json` (SHA-256 `793b7f19…54c9d`); `scripts/stack/geometry/link_net_allocation.py` and its tests.

**Output.** A candidate allocation file in a new study folder. `link-gate.json` is not rewritten; that happens with the source task.

**The three causes to resolve:**

| Links | Cause in the record | What the allocation must settle |
| --- | --- | --- |
| P-K-P-L01.01.02, L01.02.01, L03.01 | 18 envelope nets (`/E1` to `/E6`: `ENV_BUFFER`, `NOT_FALL`, `NOT_RISE`) are on K but not on the current P board | Find from the current netlists where each net ends. If P no longer takes it, the position becomes a labelled spare. If another board takes it, give it a free position on that board's links |
| P-K-P-L08 | `O2` and `O4` `SUB_SEL_A` / `SUB_SEL_B` are planning placeholders | Labelled spares (DS-248 (d)) |
| JL-P-K-JL-L01, JL-P-K-P-L01.01.01.01, .02 | 8 JL-to-P nets (`/H1`, `/H2` `SLEW_BUFFERED`; `/X1`, `/X2` `A_BUFFER`, `B_BUFFER`, `SELECTOR_REMOTE`) have no pass-through on K | List each as a K pass-through pair: its position on the JL link and on the P link, and the distance between the two K sites. K is not changed here |

**Acceptance.**

- Every net that crosses a joint in the current netlists has exactly one position; no position holds two nets.
- The existing link tests and the gate's signal-to-return rules still pass.
- Net-only failures: 0 on the four P links. The three JL-P links are listed as "waiting for K pass-through source".
- No connector size, count or site differs from `link-gate.json` and `link-resite-run2e.json`.
- Fixed hashes unchanged; `git status` clean on `design/`, `boards/` and `footprints/`; two byte-identical runs.

**STOP, return to me.** A signal with no free position on its own board's links; a result that needs a different connector size, count or site (this is the brief Revision 4 re-run trigger); two netlists that disagree about where a net ends.

**NOT RUN after this step.** The source task, FH12 footprints, the pad-level pin check, routing, physical fit.
