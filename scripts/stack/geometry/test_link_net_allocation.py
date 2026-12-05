"""link_net_allocation.py must refuse, not fall back to the tracked K board, when its K candidate is absent (DS-322)."""
import sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import link_net_allocation as lna


class MissingCandidate(unittest.TestCase):
    def test_absent_candidate_refuses_before_reading_anything(self):
        with tempfile.TemporaryDirectory() as d,mock.patch.object(lna,'ROOT',Path(d)),mock.patch.object(sys,'argv',['x','--check']):
            with self.assertRaises(SystemExit) as stop:lna.main()
        self.assertIn(lna.K_FILE,str(stop.exception))
        self.assertFalse(hasattr(lna,'K_ALT'))


if __name__=='__main__':unittest.main()
