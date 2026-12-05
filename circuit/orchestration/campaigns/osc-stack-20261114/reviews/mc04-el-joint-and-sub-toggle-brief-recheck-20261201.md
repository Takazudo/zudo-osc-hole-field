# MC-04 briefs C and D, Revision 2 (13d9ad36): focused recheck of C1, C2, C3, D1, D2, D3

Rechecked at `0822bc3b` against the review at `c65a589c` and DS-293. Read only; nothing outside this file was
written. Every schematic and PCB named here is an unvalidated draft. Line numbers are those of the Revision 2 files.

## Verdict: all six blocking items resolved; no new blocking issue; C stage 1 and D stage 2 may proceed on the briefs

Five non-blocking wording defects are listed at the end; each has an obvious reading and none fires a STOP or
fails a row by construction.

## C1 resolved: the tabbed P copy makes P parity reachable

- Stage 4 "Tabbed P copy" (lines 109 to 111) takes `TAB-EL`, `TAB-CONTROL-O2` and `TAB-CONTROL-O4` as outline in
  the copy only, as DS-293 (1) rules. The Outline row (line 128), the Boards row "every stacker courtyard inside
  the tabbed outline" (line 129) and the STOP at lines 144 to 145 replace the old STOP that fired on all six sites.
- The union is one closed loop: `TAB-EL` (x 211.405 to 310.595) shares the P edge y = 176.0 (x 94 to 317); both
  control tabs (x 24.55 to 38.45, 58.55 to 72.45) share y = 194.0 (x 1 to 94), clear of the notch at x 92.35 to 94.
  The six stacker envelopes (y 167.965 to 176.035) then lie inside it.

## C2 resolved: the allowed changes follow the FH12 precedent path by path

- Stage 2 (lines 81 to 83): "Existing symbol and footprint blocks stay byte-equal; the aggregate ... gains only
  the two new symbols."
- Switch-off row (line 131) lists the new `symbols/src/` and footprint files, the two new aggregate symbols,
  `land-patterns.json`, an optional `design/connectors/` record, and in `instrument-readiness.json` the two new
  symbol hash lines plus the DS-286 line; receipts, `scripts/libgen/` and 3D models are listed outside the path set.
- Checked against `4d5fe9c6`: every path it changed is covered. `instrument-readiness.json` hashes all of
  `symbols/src/` (114 entries) but no footprint, 3D model or `design/connectors/hirose-fh12.json`, so the two
  symbol lines plus the generator line are the full expected change there.

## C3 resolved: the stage 1 list includes the routing cases, and the term is `pnpm circuit:check`

- Stage 1 (lines 75 to 77) allows `inventory.json` and `direct-routing.json` ("two lines, two cases").
- Start (line 24) and the Evidence row (line 121) name `pnpm circuit:check` (`zudo-circuit-doc validate`), with
  `--online` never used. No "strict" or `validate.py` text remains in either brief.

## D1 resolved: the toggles go on the tabbed P copy

- Stage 0 item 5 (lines 63 to 65), stage 3 P bullet (lines 112 to 113) and the STOP at line 145 place SW201 and
  SW401 on `TAB-CONTROL-O2` and `TAB-CONTROL-O4` of task C's copy. The old "place nothing on P" branch is gone.
- At rotation 0 the 8.64 x 6.5 mm courtyard around (31.5, 185) spans x 27.18 to 35.82, y 181.75 to 188.25, inside
  the O2 tab; (65.5, 185) sits the same way inside the O4 tab.

## D2 resolved: the SUB core is a transform outside `design/`, and the pins are a row

- Scope (lines 15 to 23): the three core files stay byte-equal, the transform reaches `project_boards.py` through a
  hook defaulting to none, the lock rows and `region()` stay, and the partition overlay puts the toggles on P
  (also resolves D5). This is option (a) of the review and DS-293 (2).
- Stage 0 item 1 (lines 50 to 53) lists every pin; the Pins row (line 128) and the Switch-off row (line 130,
  "nothing under `design/spec` differs") test it; the STOP at lines 139 to 140 covers a transform that cannot work.

## D3 resolved: the verifier has a declared reference and a stated retired list

- Stage 2 "Reference" (lines 84 to 86): a SUB master at its own path, Check 1 against the tracked master by the
  `spec.json` declared list, Check 2 as `verify_variant` does today. "Floorplan" (lines 87 to 88) uses an
  in-memory overlay. "Retired list" (lines 95 to 98): SW201 and SW401 leave the retired packages and the list
  becomes the O2 and O4 boards, four harnesses and 12 `OSC_OCT0..5` pairs (14 less the two `OCT_SELECTED` nets).
- Start (lines 37 to 38) and STOPs (lines 148 to 149) keep `master.net` and `floorplan-candidate.json` intact;
  the Netlist and Links rows (lines 122 and 125) test both checks and the exact retired list.

## Brief D "change 8 says add three": a count mismatch, not a content gap

The DS-293 change list itself is not retained in the repository, so its wording was not compared. The blocks in
the Revision 2 diff that gain exactly two new bullets are stage 2 ("Reference", "Floorplan", with "Retired list"
rewriting the old retired-list bullet in place) and STOPs (SUB master, `master.net`/`floorplan-candidate.json`,
with two others rewritten). In both, three bullets carry the change when the rewritten one is counted. Every
fix the review asked for under D2, D3 and D4 is present in the text, and nothing in DS-293 (2), (3) or (5) is
missing from the brief. It does not matter for execution.

## Non-blocking: five wording defects to fix at the next revision

- D line 15 "Nothing under `design/` changes" conflicts literally with the DS-286 hash line of `project_boards.py`
  in `design/reports/instrument-readiness.json` (line 635), which the Switch-off row allows; add the exception.
- D line 144 still says "a net difference outside the comparison netlist", the D4 term that names the rejected
  `clock_node.pulse` netlist; it should read "outside the declared list", as line 148 does.
- D line 32 runs the task "after that task's stage 4", while the Status line lets stage 0 run now and line 34
  gates stage 2 on C stage 3. Only D stage 3 needs C stage 4 (the tabbed P copy); say so.
- C Switch-off row (line 131) puts 3D models outside the `boards schematic design symbols footprints` path set,
  but the precedent wrote them to `footprints/kicad/zudo-osc-hole-field.3dshapes/`, inside it. Name that folder.
  Revision 2 also dropped the courtyard rule (`courtyard_growth_mm`) for the new footprints; restore it.
- The durable seed `/mnt/project-files/osc-fh12-variant/stage3/` verifies 175 of 175 against `boards.sha256`, but
  holds no `fh12v-lib`, which every copied `sym-lib-table` names. The seeded worktree must rebuild it through
  `variant.py` before any ERC of the seed itself; C stage 3 writes its own library to the new output root.

## NOT RUN in this recheck

- `pnpm circuit:check`, `regen-all.sh` and KiCad: no recheck term needed them; no source was changed.
- Comparison with the DS-293 change list text: not retained in the repository.
