# JR hand-routing trial (DS-336 option 0, DS-337)

Unvalidated draft record. The owner chose hand routing for JR's open edges (DS-336 option 0). The trial ran in KiCad
10.0.6 pcbnew's interactive router on the owner's Mac, driven by computer use, from the pilot 6b JR board
(`start-sha-check.txt`). This folder keeps the record only; the routed board is not merged into
`boards/osc-jack-right/`.

## 36 edges routed in 10 batches; unconnected 282 to 247 with 0 Mac DRC errors

- 172 edges tried: 36 routed, 120 failed, 16 skipped by pattern. 96 long edges (30 to 150 mm) were never tried.
- Batch yield fell from 8/10 and 12/20 to between 0 and 5 of 20; the run stopped on its stop rule.
- 0 footprints moved in every saved snapshot; 12 self-made DRC problems were repaired (see `RESULTS.md`).
- Failures: QFN pad 15/16 escapes with no free via site, boxed-in SOIC pads, and long edges through the dense
  QFN/SOIC columns, where Shove moves other nets' vias.

## Pinned oracle agrees: 0 errors, 247 unconnected, no parity change

`oracle-drc.json`: KiCad 10.0.6 through `scripts/kicad/run.sh` (pinned image), with the same project and rules files
and the tracked JR schematic, on the start and final boards. Start: 0 errors, 861 warnings, 282 unconnected, 43 parity
items. Final: 0 errors, 861 warnings, 247 unconnected, the same 43 parity items. The 43 parity items predate the trial.

## Hand routing is spent on this placement; the board stays study evidence (DS-338)

The design authority ruled that the hand-trial board does not enter the tracked JR board and is not a routing base.
Any future kept hand copper must enter as a committed source applied by a generator, under its own ruling. Next for JR
is the relaxed-guard relief study (`jr_relief_guard/`), with the failed edges here as its named test list. Brief:
`circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-next-plan-after-hand-trial-brief-20261206.md`.

## Files

| File | Content |
| --- | --- |
| `RESULTS.md` | Per-batch summary, DRC repairs and the per-edge table, rebuilt from the routing log and reports |
| `drc-summary.json` | Counts from each Mac DRC JSON, plus the board and zip hashes |
| `start-sha-check.txt` | Check that the start board is the pilot 6b board (909bc917…d19a) |
| `oracle-drc.json` | Pinned-image DRC counts for the final board |

The board itself (12.9 MB) and the full DRC JSON files are kept outside Git in the project files:
`osc-fh12-variant/hand-trial/jr-hand-trial-batch9.zip`, sha256
`a2a52994b241f7cdcb0063ab3e29fade8d6e6610c850103c613cacbfb2d0d1a4`. Final board sha256
`b7c9d1f015d63db05f6b67a92d2446acd069f445bddf2b26ed96074917331f26`.

## Limits

- Mac DRC used KiCad 10.0.6 outside the pinned image; schematic parity was NOT RUN there (no schematic in the bundle).
- Router mode and failure reasons for batches 6 to 10 are partly "not recorded"; six rows note a report and log
  conflict (`RESULTS.md`).
- No routing, DRC or count here shows the board is complete, correct or manufacturable.
