# Front-board re-placement around the FH12 sites (DS-271)

Status: brief, awaiting independent brief review (DS-248 (e)). Unvalidated draft; nothing adopted; #318 stays HOLD. All limits are ASSUMED.

Author: DS-03 design authority. Recorded by the manager.

## Scope

- Re-place JL first, then JR. This is a new study folder working on copies, and its switch is off by default.
- P is not touched. It stays the DS-270 candidate, with C122/U102 at 5.31 mm recorded.
- The JL and JR eviction outputs of DS-269 and DS-270 are evidence only. They are not candidates.

## Step 0: screen before any placer work

For each board and face, compare:

- the area needed: courtyards with the DS-245 allowance;
- the usable free area left after fixed hardware, link bodies, hard tail zones, holes and keep-outs.

SMD parts may choose their face. A combined fill above 0.90 is a STOP, and the brief returns to the design authority.

## Fixed

- The lock file, byte-equal.
- Every locked part, every through-hole part, the GH headers, test points, outline and holes.
- The link sites and slots from `link-gate.json` and `link-resite-run2e.json`.
- K run 2h, byte-equal.

## Method

Use the method K used (K brief Revision 3 step C, DS-245, and the DS-264 hand-placement rule):

- function rectangles arranged in rows;
- each IC kept with its block;
- the six-step ownership rule;
- channels between the rows.

## Must-keeps

- **M1:** each bypass rail pad within 3.0 mm of its supply pad.
- **M2:** inverting-node pads within 5.0 mm of the amplifier pin.
- **M3 (new for jack boards):** a part wired directly to a jack or pot pin stays within 10 mm of that pin.

## Faces

- The rear is preferred for ICs.
- The front may take any SMD part whose recorded maximum height is 3.0 mm or less, placed at least 1.0 mm clear of every panel-hardware courtyard.
- Heights come from the component owner bundles. A part with no recorded height stays on the rear.
- The recorded planes give 8.0 mm between the JL face (z −10) and the panel rear (z −2).
- Trimmers and through-hole parts keep their face.

## Link zones

- Nothing may sit in a connector body, latch margin or hard tail zone, except trimmed through-hole leads.
- Only exempt low parts may sit in the goal zone.

## Acceptance, per board

| Item | Term |
| --- | --- |
| Placement | 0 unplaced, 0 courtyard overlaps (by the box test and by KiCad 10.0.6 DRC), parity 0, footprint count unchanged |
| Fixed inputs | Lock and K byte-equal; no locked or through-hole part moved |
| Links | No body, latch-margin, tail-zone or loop failure on the board's links |
| M1 | At most 2 % of pairs missed, each one named (JL has 208 pairs, JR has 194) |
| M2 | Not below today's board (JL 1 of 131, JR 4 of 156); 60 % is a reported goal |
| M3 | Reported, with a goal of 95 % |
| Fill | At most 0.95 per face |
| Same-face spills | At most 10 |
| Ratsnest | Reported against today's board; an increase over 10 % is named as a compromise |

Across all 62 links: at most 7 may fail, and all of those must be net-only.

## Rounds and STOP

- Each board gets three plan rounds. An IC still without room after three rounds goes back to the design authority for hand placement.
- STOP if:
  - the screen fails;
  - a fixed part would have to move;
  - K would have to change.
- If the screen stops, the question goes to the owner: move the link sites and re-run K, or change the links.

## Reproducibility

- Hash every input.
- Make two byte-identical runs per board, compared with `repro_compare.py`.
- Runs 2e, 2g and 2h, and the DS-269 and DS-270 runs, must still reproduce.
- `git status` must be clean on `design/`, `boards/` and `footprints/`.
- Run KiCad 10.0.6 only through `scripts/kicad/run.sh`.

## Review

One independent result review covers JL, JR and P together.

## NOT RUN

- The front-face height check against the panel.
- Routing of JL, JR and P, zone refill and ERC. The routed drafts in the repository no longer match any candidate.
- Net allocation, FH12 footprints, lead trimming and physical fit.
