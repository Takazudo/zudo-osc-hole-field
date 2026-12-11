"""MC04-S7: pin-to-pin warning parity when a master warning's two pins now sit on different boards."""
import json
import unittest

from scripts.schgen.check_board_erc import projected_identities

ident = lambda w: json.dumps({k: w[k] for k in ('type', 'description', 'items')}, sort_keys=True)  # noqa: E731
DESC = 'Pins of type Unspecified and Passive are connected'
LED = 'Symbol D601 Pin 2 [A, Unspecified, Line]'
DIODE = 'Symbol D2125 Pin 1 [K, Passive, Line]'
HEADER = 'Symbol J900001 Pin 7 [7, Passive, Line]'
SAME = {'type': 'pin_to_pin', 'description': DESC, 'items': ['Symbol D701 Pin 1 [K, Unspecified, Line]', 'Symbol D2201 Pin 2 [A, Passive, Line]']}
BOARDS = {'D601': 'JL', 'D2125': 'K', 'D701': 'JL', 'D2201': 'JL'}


def w(*items):
    return {'type': 'pin_to_pin', 'description': DESC, 'items': sorted(items)}


class Projection(unittest.TestCase):
    def check(self, projected, baseline):
        a, e, _ = projected_identities(projected, baseline, BOARDS, ident)
        return a == e

    def test_split_warning_projects_to_a_header_pin(self):
        self.assertTrue(self.check([w(LED, HEADER), SAME], [w(LED, DIODE), SAME]))

    def test_split_warning_with_another_panel_pin_fails(self):
        self.assertFalse(self.check([w('Symbol D602 Pin 2 [A, Unspecified, Line]', HEADER), SAME], [w(LED, DIODE), SAME]))

    def test_same_board_warning_must_match_exactly(self):
        moved = dict(SAME, items=['Symbol D701 Pin 1 [K, Unspecified, Line]', HEADER])
        self.assertFalse(self.check([w(LED, HEADER), moved], [w(LED, DIODE), SAME]))

    def test_split_warning_with_a_non_passive_far_pin(self):
        # Addendum 11 T2. Old: the description had to equal the master one, so a split warning whose far pin was an
        # open-collector comparator output (master) and is a passive interface pin (projection) failed. New: the far
        # pin's type is left out on both sides; the kept pin, its type and the warning type still have to match.
        # Reason: the S3 clip pairs put a clip LED cathode on JR and its LM393 outputs on K (DS-381).
        led_k = 'Symbol D601 Pin 1 [K, Unspecified, Line]'
        comp = 'Symbol U2125 Pin 1 [OUT, Open collector, Line]'
        master = {'type': 'pin_to_pin', 'description': 'Pins of type Unspecified and Open collector are connected',
                  'items': sorted([led_k, comp])}
        proj = {'type': 'pin_to_pin', 'description': 'Pins of type Unspecified and Passive are connected',
                'items': sorted([led_k, HEADER])}
        boards = {**BOARDS, 'U2125': 'K'}
        a, e, _ = projected_identities([proj], [master], boards, ident)
        self.assertEqual(a, e)
        other = dict(proj, items=sorted(['Symbol D601 Pin 1 [K, Passive, Line]', HEADER]))
        a, e, _ = projected_identities([other], [master], boards, ident)
        self.assertNotEqual(a, e)

    def test_a_missing_warning_fails(self):
        self.assertFalse(self.check([SAME], [w(LED, DIODE), SAME]))


if __name__ == '__main__':
    unittest.main()
