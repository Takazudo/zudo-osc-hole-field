"""FA stage 1b step 1 (DS-354): SUB logic rows of the oscillator current worksheet come only from bundle facts."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from design.spec.modules import build_oscillator_current as boc  # noqa: E402

RAILS = ('+12V', '-12V', '+5V')


def part(key, symbol):
    return NS(key=key, prefix='U', symbol=f'zudo-osc-hole-field:{symbol}')


class SubRows(unittest.TestCase):
    def run_rows(self, parts):
        typ, upper, rows = dict.fromkeys(RAILS, 0.0), dict.fromkeys(RAILS, 0.0), []
        open_loads = boc.sub_rows(NS(parts=parts), typ, upper, rows)
        return typ, upper, rows, open_loads

    def test_no_sub_parts_add_nothing(self):
        self.assertEqual(self.run_rows([part('SYNC.1', 'SN74HC14DR')]), (dict.fromkeys(RAILS, 0.0), dict.fromkeys(RAILS, 0.0), [], []))

    def test_sub_rows_cite_bundle_facts_and_keep_hc00_open(self):
        parts = [part('U_SUB_FF.1', 'SN74HC74DR'), part('U_SUB_FF.2', 'SN74HC74DR'), part('U_SUB_NAND.1', 'SN74HC00DR'),
                 part('U_SUB_SCHMITT1.1', 'SN74HC14DR'), part('SYNC.1', 'SN74HC14DR')]
        typ, upper, rows, open_loads = self.run_rows(parts)
        by = {r['symbol']: r for r in rows}
        self.assertEqual(set(by), {'SN74HC74DR (SUB)', 'SN74HC14DR (SUB)'})
        ff = boc.bundle_fact('ti-sn74hc74dr', 'fact-flipflop-quiescent-table-max')['value'] * 1e3
        hc14 = boc.bundle_fact('ti-sn74hc14dr', 'fact-schmitt-quiescent-table-max')['value'] * 1e3
        self.assertAlmostEqual(by['SN74HC74DR (SUB)']['planning_unit_mA']['+5V'], ff)
        self.assertAlmostEqual(by['SN74HC14DR (SUB)']['planning_unit_mA']['+5V'], hc14)
        self.assertEqual(by['SN74HC74DR (SUB)']['whole_packages'], 1)
        self.assertIn('fact-flipflop-quiescent-table-max', by['SN74HC74DR (SUB)']['source'])
        self.assertAlmostEqual(upper['+5V'], ff + hc14)
        self.assertEqual((upper['+12V'], upper['-12V']), (0.0, 0.0))
        self.assertTrue(any('SN74HC00DR' in x and 'UNRESOLVED' in x and 'fact-nand-electrical-limits' in x for x in open_loads))
        self.assertTrue(any('DS-354' in x for x in open_loads))

    def test_unknown_sub_package_stops(self):
        with self.assertRaises(ValueError):
            self.run_rows([part('U_SUB_X.1', 'CD74HC221M96')])

    def test_missing_fact_names_component_and_fact(self):
        with self.assertRaisesRegex(ValueError, r'^ti-sn74hc74dr: fact-does-not-exist not retained$'):
            boc.bundle_fact('ti-sn74hc74dr', 'fact-does-not-exist')


if __name__ == '__main__':
    unittest.main()
