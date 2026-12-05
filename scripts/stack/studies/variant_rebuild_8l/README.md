# FH12 variant rebuild on eight layers: STOP at stage 0, the chain is not built from the tracked boards

Brief `mc04-variant-rebuild-8l-brief-20261204.md` Revision 1 (DS-321 step 3, DS-323), worktree wt-b. Start commit
`1229b1e1`, the DS-322 merge, reached by fast-forward. `regen-all.sh` left nothing to commit, and
`pnpm circuit:check` passes before and after. Every board is still an unvalidated draft and #318 stays HOLD.
Stage 1 was not started. No board copy was built, nothing was written to
`/mnt/project-files/osc-fh12-variant/eight-layer/`, and the six-layer durable folders were only read. The full
record is in `stage0.json`.

## The tracked boards are eight-layer and equal the definitions hashes

JR is `1dc55099…`, JL `94d79e3d…` and K `e866406a…`. Each has 8 copper layers. Their placement equals the
six-layer tracked boards at `39b23683`; for JR, 0 of 1,027 footprints differ.

## The variant chain has five steps, and steps 2 and 3 also write P, EL and O1 to O5

| Step | Command | Writes |
| --- | --- | --- |
| 1 | `fh12_variant/run_variant.sh --variant` | `fh12v-<id>` schematics and netlists for all eight boards |
| 2 | `fh12_variant/run_s3.sh --stage3` | stage 3 placement and FH12 parts: `fh12s3-<id>` for K, JL, JR, P, EL, O1, O3, O5 |
| 3 | `fh12_variant/rules_s3.py --stage3 OUT` | `fh12s3r-<id>` with land rules 1 and 2, all eight boards |
| 4 (K) | `sub_toggle_variant/run_sub_s3.sh --stage3` | `subs3-osc-core`, and `subs3-osc-control` for P |
| 5 | `fh12_mount_agnd/run_mount.sh --stage2` | `mntb-` and `mnta-<id>` for K, JL, JR, P, O1, O3, O5; `mntp-` for EL |

## STOP: run_s3.sh would need a change to take the tracked boards

Lines 18–24 of `run_s3.sh` hard-code the stage 3 sources as fixed paths, and no argument can replace them:

- K: `.circuit-cache/mc04-k-replace/run2h/fixed/board/k-candidate.kicad_pcb`
- JL, JR and P: `.circuit-cache/front-replace/run282/<key>/board/`

All of these sources are six-layer candidate boards. Only EL and O1 to O5 come from the tracked boards. Steps 3 to 5
read only the output of step 2 and the durable six-layer copies.

## STOP: the chain sources and the tracked boards are placed differently

Each tracked board was compared with its six-layer stage 3 reference `fh12s3-<id>` on reference, pose and face.

| Board | Same reference, other pose or face | Only in tracked | Only in reference (all FH12) |
| --- | --- | --- | --- |
| JR | 782 of 1,027 | 30 | 7 |
| JL | 839 of 1,081 | 31 | 10 |
| K | 3,625 of 4,069 | 392 | 62 |

The six-layer variant line was built from the K placement candidate (run2h) and the front-replace candidates (run282).
The tracked boards still have the older placement with the J9 link connectors. A rebuild from the tracked boards would
therefore fail the Placement row by thousands of footprints, and that is a STOP in the brief.

## The switch is off by default

All five commands print "nothing run" when given no argument, and `git status` stays empty afterwards.

## No chain script names an inner layer or a six-layer table

The only layer names in the chain are F.Cu and B.Cu face checks, which hold on eight layers too. The places are listed
in `stage0.json`.

## Every plane and fill comes from the source board

- `run_s3.sh` copies the source board and adds parts to it.
- `rules_s3.py` makes a byte copy.
- `run_sub_s3.sh` and `run_mount.sh` copy and re-net the board without refilling it. Refills happen only in scratch
  copies.

The six-layer `mnta-` references carry these zones:

| Reference | Zones | Planes | Keep-outs |
| --- | --- | --- | --- |
| JR | 159 | one each on In1.Cu, In3.Cu and In4.Cu | 44 |
| JL | 128 | one each on In1.Cu, In3.Cu and In4.Cu | 46 |
| K | 0 | none | none |

K has no zones because the run2h candidate has none.

## A new brief decision is needed to continue

JR pilot 4 built its eight-layer copy by applying the eight-layer transform (`s8_make.py`) to the six-layer variant copy
`mnta-osc-jack-right`. It did not rerun the chain. To keep the variant placement, either:

- apply the DS-318 transform to each six-layer variant copy, or
- seed the chain with eight-layer versions of the run2h and run282 candidates.

The JL, JR and P run282 sources are absent from wt-b in any case.

## NOT RUN

- **Stages 1 and 2, acceptance and the second run.** Stopped at stage 0. For the same reason there is no `compare.json`, durable copy or `SUPERSEDES.md`.
- **Routing**, placement relief and part shifts.
- **The neck-down lists and In6.Cu areas.**
- **P and EL copies, and the EL, tabbed-P and CLT copies.**
- **The dielectric stackup, fabricator review and cost.** No quote was requested.
- **Electrical checks and physical fit.**
