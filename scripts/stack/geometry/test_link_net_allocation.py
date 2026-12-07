"""link_net_allocation.py reads the tracked K board and refuses before reading anything when an input is absent (DS-346)."""
import sys,tempfile,unittest
from pathlib import Path
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parent))
import link_net_allocation as lna


class Inputs(unittest.TestCase):
    def test_k_source_is_the_tracked_board(self):
        self.assertEqual(lna.K_FILE,'boards/osc-core/osc-core.kicad_pcb')
        self.assertNotIn('.circuit-cache',' '.join(lna.inputs()))

    def test_each_absent_input_refuses_before_reading_anything(self):
        for absent in lna.inputs():
            with tempfile.TemporaryDirectory() as d:
                root=Path(d)
                for p in lna.inputs():
                    if p!=absent:
                        (root/p).parent.mkdir(parents=True,exist_ok=True);(root/p).write_text('')
                with mock.patch.object(lna,'ROOT',root),mock.patch.object(sys,'argv',['x','--check']),\
                     mock.patch.object(lna,'project',side_effect=AssertionError('read before the input check')):
                    with self.assertRaises(SystemExit) as stop:lna.main()
                self.assertIn(absent,str(stop.exception))


if __name__=='__main__':unittest.main()
