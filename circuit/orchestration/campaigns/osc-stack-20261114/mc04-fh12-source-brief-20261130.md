# FH12 source task brief (DS-248 step 6, DS-283)

Status: unreviewed brief, issued by DS-283 for independent brief review before it runs. Limits ASSUMED. Nothing adopted; #318 stays HOLD. Every schematic and PCB here is an unvalidated draft.

## Principle

The links enter the sources as a variant behind a switch that is off by default. With the switch off, every tracked output is byte-identical. This keeps the flat-link stack unadopted while making it checkable.

## Start

`bash scripts/checks/regen-all.sh`; `pnpm circuit:check` before and after; KiCad 10.0.6 through `scripts/kicad/run.sh` only.

## Stage 0, inventory, no edits

Name the producers that write the connector and harness records in `design/partition/partition.json`, the board schematics, the board netlists and `link-gate.json`. If the chain cannot carry a switch without changing default outputs, STOP.

## Stage 1, sources under the switch

1. **Parts.** Use the owner bundle `component-hirose-fh12-0-5sh`. Footprints exist for 8, 14, 26 and 40 circuits. Symbols exist for 14 and 26 only; the 8 and 40 circuit symbols are added under `circuit/WORKFLOW.md` from the same source.
2. **Links.** For each of the 61 populated links, one FH12 part on each of its two boards, with the pin map from `scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json`. Spares go to AGND at both ends (DS-77).
3. **Pin order across the cable.** For each link, state how pin n at one end meets its pin at the other, derived from the retained cable drawing and the connector orientation at both sites. A script tests it for all 61. Where it is derived and not sourced, it is marked ASSUMED.
4. **K pass-throughs.** The 8 JL-to-P nets become nets on K that join the two K connectors of each pair.
5. **GH parts.** Every GH header and harness entry gets a disposition: replaced by a named link, or kept with the reason. A GH part carrying a net that no link carries is a STOP.
6. **Gate.** The allocation becomes the variant's gate file. The tracked `link-gate.json` is untouched while the switch is off.
7. **Regenerate** the variant into a candidate tree, and run ERC on it.

Before link P-K-P-L01.01.02 is dropped, record why P no longer takes the 12 `NOT_FALL` / `NOT_RISE` nets: the P source change or decision that removed them. If that cannot be shown, the link stays populated with spares and returns to the design authority.

**Checkpoint.** Stage 1 results are recorded before stage 2 starts. No ruling is needed unless a STOP fires.

## Stage 2, connectors on copies of the candidates

On copies of K run 2h, JL, JR, P, O1, O3 and O5:

- place each FH12 footprint at its site (`link-gate.json`, `link-resite-run2e.json`, and the seven 1.4 mm P shifts of DS-269);
- remove the GH headers marked "replaced"; no other part moves;
- assign nets from the variant netlist.

## Acceptance

| Item | Term |
| --- | --- |
| Switch off | `regen-all.sh` leaves no difference; fixed hashes unchanged |
| ERC on the variant | 0 errors; warnings compared with `master-erc-warning-baseline.json`, each new one listed |
| Nets | Every crossing net has both ends on mated pins; no position carries two nets; the pin-order test passes for 61 links |
| Counts | 61 links populated, 1 site pair reserved; GH disposition list complete |
| Boards with connectors | Schematic parity 0; 0 courtyard overlaps; no existing footprint moved; lock byte-equal |
| Tests | `scripts/schgen` unit tests and `pnpm circuit:check` pass |
| Reproducibility | Two byte-identical runs |

## STOP, return to the design authority

- The switch cannot be isolated.
- A symbol or footprint pin count or pad numbering disagrees with the owner bundle.
- An FH12 courtyard overlaps a fixed part or a placed part.
- A GH part has no clear disposition.
- An ERC error that the variant cannot clear.

## Effect on the candidates

K run 2h, JL, JR and P stay the placement candidates. The copies with connectors are new candidates built on them; "byte-equal to run 2h" becomes "no existing footprint moved".

## Open design item, reported, not changed here

The K pass-through pairs span 123.0 and 151.3 mm between K sites. Eight buffered signals crossing K that far is a routing question for the K routing brief.

## NOT RUN after this task

Routing, including the pass-through tracks; zone refill; the step 7 link re-check; lead trimming; physical fit.

## Reviews

Independent brief review before the run, because the task edits generators. Independent result review after.
