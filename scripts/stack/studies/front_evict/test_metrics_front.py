"""DS-401: the canonical M2 measure matches every amplifier part type of io-partition.json."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fe_common as F  # noqa: E402
import metrics_front as MF  # noqa: E402

# IC part types with no M2 inverting node, each with its reason
NOT_AMPLIFIER = {
    'AS3340D': 'VCO core; its pins are not op-amp inputs',
    'CD74HC221M96': 'logic (monostable)',
    'LF398M/NOPB': 'sample-and-hold; no exposed inverting-input node in the M2 rule',
    'LM393BIDR': 'comparator; outside the M2 amplifier rule',
    'NOISE2': 'noise source',
    'REF5050AIDR': 'voltage reference',
    'SN74HC00DR': 'logic', 'SN74HC14DR': 'logic', 'SN74HC74DR': 'logic',
    'TMUX6112PWR': 'analogue switch', 'TMUX7412FRRPR': 'analogue switch',
}


class AmpKeys(unittest.TestCase):
    def setUp(self):
        self.mpns = sorted({p.get('mpn') or '' for p in F.load_io().values() if p['ref'].startswith('U')})

    def test_every_ic_type_is_matched_or_classified(self):
        open_types = [m for m in self.mpns if MF.amp_key(m) is None and m not in NOT_AMPLIFIER]
        self.assertEqual(open_types, [])

    def test_every_key_matches_a_part(self):
        used = {MF.amp_key(m) for m in self.mpns}
        self.assertEqual(sorted(set(MF.AMP_PINS) - used), [])

    def test_lm13700_slash_spelling(self):
        self.assertEqual(MF.amp_key('LM13700M/NOPB'), 'LM13700M_NOPB')

    def test_classified_types_are_not_matched(self):
        self.assertEqual([m for m in NOT_AMPLIFIER if MF.amp_key(m)], [])


if __name__ == '__main__':
    unittest.main()
