"""One worktree .spiceinit writer at a time.

Several tools write ROOT/.spiceinit (`set ngbehavior=ps`) because the pinned oracle runs ngspice with the worktree
as its working directory, and each tool refuses to replace an existing file and removes its own file when done. Two
tools running at once in one worktree therefore collide: the second refuses, or the first removes the file while the
second still simulates. DS-400 (5): every writer holds this one lock from before it creates the file until after it
removes it, so concurrent writers wait instead of colliding. The lock is per worktree, like the file.
"""
from contextlib import contextmanager
import fcntl
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def lock_path(root=ROOT):
    return Path(root) / '.circuit-cache' / 'spiceinit.lock'


_HELD = {}  # resolved lock path -> [open file, nesting depth] for this process


class Hold:
    """One acquire() of the lock; release() takes it back once."""

    def __init__(self, key):
        self.key, self.released = key, False


def acquire(root=ROOT):
    """Block until this process holds the worktree lock; return the hold that release() takes. Re-entrant within one
    process: a nested acquire (a locked writer calling another locked writer) only deepens the hold instead of
    waiting on itself, and the file lock is dropped when the outermost hold is released."""
    path = lock_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    key = str(path.resolve())
    if key in _HELD:
        _HELD[key][1] += 1
        return Hold(key)
    handle = open(path, 'a')
    fcntl.flock(handle, fcntl.LOCK_EX)
    _HELD[key] = [handle, 1]
    return Hold(key)


def release(hold):
    if hold is None or hold.released:
        return
    hold.released = True
    entry = _HELD[hold.key]
    entry[1] -= 1
    if entry[1] == 0:
        del _HELD[hold.key]
        fcntl.flock(entry[0], fcntl.LOCK_UN)
        entry[0].close()


def held(root=ROOT):
    """Nesting depth of this process's hold on the worktree lock (0 when not held)."""
    entry = _HELD.get(str(lock_path(root).resolve()))
    return entry[1] if entry else 0


@contextmanager
def spiceinit_lock(root=ROOT):
    handle = acquire(root)
    try:
        yield
    finally:
        release(handle)
