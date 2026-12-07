"""Interface-net screen of verify_cross_board follows the partition's crossing kind (review of DS-346 5a, finding 5)."""
import unittest

from scripts.schgen.verify_cross_board import interface_net_error, panel_tie_nets


class InterfaceNet(unittest.TestCase):
    def test_tip_net_admitted_as_a_panel_tie_passes(self):
        partition = {'harnesses': [{'signals': [{'net': '/M4A/1_TIP', 'kind': 'panel_tie_input'},
                                                {'net': '/F1/BP_CORE', 'kind': 'buffered signal/reference'}]}]}
        ties = panel_tie_nets(partition)
        self.assertEqual(ties, {'/M4A/1_TIP'})
        self.assertIsNone(interface_net_error('/M4A/1_TIP', set(), ties))

    def test_other_tip_storage_and_sensitive_nets_still_refuse(self):
        self.assertIn('raw/storage/summing', interface_net_error('/M4A/2_TIP', set(), {'/M4A/1_TIP'}))
        self.assertIn('raw/storage/summing', interface_net_error('/H1/HOLD_CAP', set(), set()))
        self.assertIn('Sensitive', interface_net_error('/M4A/1_TIP', {'/M4A/1_TIP'}, {'/M4A/1_TIP'}))
        self.assertIsNone(interface_net_error('/F1/BP_CORE', set(), set()))
        self.assertIsNone(interface_net_error(None, set(), set()))

    def test_a_harness_without_signals_has_no_ties(self):
        self.assertEqual(panel_tie_nets({'harnesses': [{'id': 'JBBB'}]}), set())


if __name__ == '__main__':
    unittest.main()
