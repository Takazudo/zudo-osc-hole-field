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


def acquire(root=ROOT):
    """Block until this process holds the worktree lock; return the handle that release() takes."""
    path = lock_path(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, 'a')
    fcntl.flock(handle, fcntl.LOCK_EX)
    return handle


def release(handle):
    if handle is not None and not handle.closed:
        fcntl.flock(handle, fcntl.LOCK_UN)
        handle.close()


@contextmanager
def spiceinit_lock(root=ROOT):
    handle = acquire(root)
    try:
        yield
    finally:
        release(handle)
