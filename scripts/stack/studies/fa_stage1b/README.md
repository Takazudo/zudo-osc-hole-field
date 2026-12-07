# FA stage 1b: sources (in progress)

This is DS-350, Addendum 7, stage 1b, with DS-353 (FA approved), DS-354 (SUB in scope, open parts stay open) and DS-355 (SW201/SW401 rotation exception).
- Branch `local/fh12-adopt-20261207`, worktree wt-b.
- Every board is an unvalidated draft, and #318 stays HOLD.
- The lock stays byte-equal (`297300b0…8dbe8`).

## Records

- `records/board-remove-callers.txt`: pcbgen and panel tools that still call `BOARD.Remove()`. These are a known risk of the KiCad 10.0.6 binding quirk fixed in `sync.py` by `discard()` (19ce68f2). Any of them that stage 1b or 1c runs moves to `discard()`, with a test.
