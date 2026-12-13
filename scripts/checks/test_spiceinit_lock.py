"""The worktree .spiceinit lock is re-entrant within one process and exclusive across processes (DS-400 (5))."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.kicad import spiceinit_lock as lock  # noqa: E402

PROBE = ('import fcntl,sys\n'
         'f=open(sys.argv[1],"a")\n'
         'try:\n fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)\nexcept BlockingIOError:\n print("busy")\nelse:\n print("free")\n')


class SpiceinitLock(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def other_process(self):
        return subprocess.run([sys.executable, '-c', PROBE, str(lock.lock_path(self.root))], capture_output=True,
                              text=True, timeout=30, check=True).stdout.strip()

    def test_nested_acquire_does_not_wait_on_itself(self):
        with lock.spiceinit_lock(self.root):
            with lock.spiceinit_lock(self.root):
                self.assertEqual(lock.held(self.root), 2)
                self.assertEqual(self.other_process(), 'busy')
            self.assertEqual(lock.held(self.root), 1)
            self.assertEqual(self.other_process(), 'busy')
        self.assertEqual(lock.held(self.root), 0)
        self.assertEqual(self.other_process(), 'free')

    def test_release_is_idempotent_per_hold(self):
        outer = lock.acquire(self.root)
        inner = lock.acquire(self.root)
        lock.release(inner)
        lock.release(inner)
        self.assertEqual(lock.held(self.root), 1)
        lock.release(outer)
        lock.release(None)
        self.assertEqual(lock.held(self.root), 0)
        self.assertEqual(self.other_process(), 'free')


if __name__ == '__main__':
    unittest.main()
