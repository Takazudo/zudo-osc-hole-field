# MC04-S17: front-face K connectors for the six links on the five open ICs

Study only. Rows-level evidence on unvalidated drafts. Nothing is adopted. Every board and schematic stays an
unvalidated draft, check 5 stays NEEDS_DESIGN and #318 stays HOLD.

- Brief: `circuit/orchestration/campaigns/osc-stack-20261114/mc04-s17-front-face-links-brief-20261129.md`, Revision 3,
  admitted by DS-230 (rulings DS-225 to DS-229). `pins.json` records its SHA-256, read from the file when the pins
  were written; no constant in the code holds it.
- Report: `mc04-s17-report-20261129.md` in the same campaign folder.

## Files

| File | Role |
| --- | --- |
| `s17.py` | The driver and the S17 library. It imports S12's `s12.py` and, through it, the gate and the S8 to S10 modules |
| `test_s17.py` | Mutations M1 to M31, with the brief's rectangles, windows and verdict words copied in |
| `c3_heartbeat.py` | The no-op child of control C3 (detachment) |
| `pins.json` | Source pins, written before arm 0 and committed before the driver starts |
| `result.json` | Verdicts, bounds, controls, counts and digests |
| `bulk-manifest.json` | SHA-256 and size of every file in `.circuit-cache/mc04-s17/` |
| `checkpoints/` | Controls, per-stage plans and states, guard summaries, logs, the overlay count and the clock (`run.json`) |
| `candidates/` | `scene-<id>.json` for each scene that passes stage 3 full |

## How the front-face links reach the gate's code (Ruling F7)

The study builds the record of a front-face link itself (`ff_record`): the base record with `geometry` holding only
`front_connector`, `front_run`, `KF_connector`, `KF_run` and, on the U-fold, `loop`; `displaced` holding `front B`,
`K F (field)`, `K F (run)` and `K F (latch)`; and a `front_face` key. Keys that only mean something on the Z path are
removed, so that a reader of them fails visibly.

Such a record is never passed to `links_gate.displaced`, `World.scene_links`, `slot_moves.link_rects`,
`links.add_placed`, `Arm1.figures`, `s12.link_figures` or `s12.judge`. The placed index of a scene
(`scene_placed`) passes only Z-path records to `links_gate.placed_index` and adds the front rectangles of the other
front-face links itself.

The only run-time replacement is `links_gate_part2.Field`. `FrontFaceField` is a subclass installed at import, so
before any fork pool starts. Its `__init__` gives the base class the scene without the front-face records, then adds
`front_connector` and `front_run` on (front, B), and `KF_connector`, `KF_run` and `KF_connector` grown by the latch
margin on (K, F). `links_gate_part2.replace_all` (the rows replay) and the S8 `build_field` (the overlay search) both
reach it through the module attribute. Control C2 and mutations M10 and M11 hold it to the gate's behaviour.

## Code for each ruling

| Ruling | Code |
| --- | --- |
| F3, U-fold | `windows` (S, T and the fold, rounded with `r4`), `ff_geometry` with path `U`, `g1` |
| F3b, S path | `windows` (12.8 and X), `ff_geometry` with path `S`, `opposite_cables` (from `flex-links.json`) |
| F4, G1 to G8 | `g1`, `g2_test` to `g8_test`, `gtests` (in order, first failure), `ff_displaced` |
| F5, acceptance | `replay_one` (A0 per IC, `s12.check_rows`), `judge17` (A5 restated by `a5_ff`, A7 to A11 by `s12.overlay_part`, S16's `TypeError` handling), `classify_lite`, `OverlayCounter`, `verdicts` |
| F7, records | `ff_record`, `scene_out`, `scene_placed`, `FrontFaceField` |
| F7, slices | `Slice` ends a slice at a checkpoint (exit code 4); `--continue` starts the next. `--resume` after an interruption counts against the 3 resumes |
| F7, tripwire | `record_stop`, `start_gate` (S16b Ruling Q5, with `/mnt/project-files/osc-s17-cache/stops/`) |
| F7, digests | `checkpoint_digests` leaves out `checkpoints/guard/`, `run.json`, the C3 folder and the bulk index (DS-220) |
| Stages | `census_a` (stage 1), `stage2`, `stage3` with `joint_plan`, `census_b` and `stage4`, `stage5` |

## Running

| Command | Effect |
| --- | --- |
| `s17.py --write-pins` | Writes the pins, once, before the recorded run |
| `s17.py --run` | Starts the recorded run (first slice) |
| `s17.py --continue` | Starts the next slice after a slice ended at a checkpoint (a planned continuation, not a resume) |
| `s17.py --resume` | Resumes after an interruption, at most 3 times |
| `s17.py --check` | Pins, digests and the cache against its manifest (`PARTIAL CHECK` when the cache is absent), and 3 replays |
| `s17.py --gate` | Evaluates only the start gate; M14 uses it on scratch paths |
| `s17.py --time-census LINK` | The disclosed arm B census timing before pins; development output only (`S17_DEV_OUT`) |
