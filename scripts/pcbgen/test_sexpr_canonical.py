import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.pcbgen.sexpr_canonical import canonical  # noqa: E402

FP = '(footprint "R" (layer "F.Cu")\n\t(uuid "a")\n\t(at 1 2 90)\n\t(property "Reference" "R1" (at 0 0) (effects (font (size 1 1))))\n)'


class CanonicalTests(unittest.TestCase):
    def test_child_order_and_whitespace_ignored(self):
        swapped = '(footprint "R" (at 1 2 90) (uuid "a")\n (property "Reference" "R1" (effects (font (size 1 1))) (at 0 0)) (layer "F.Cu"))'
        self.assertEqual(canonical(FP), canonical(swapped))

    def test_atom_order_and_values_kept(self):
        self.assertNotEqual(canonical(FP), canonical(FP.replace('(at 1 2 90)', '(at 2 1 90)')))
        self.assertNotEqual(canonical(FP), canonical(FP.replace('(at 1 2 90)', '(at 1.1 2 90)')))

    def test_added_or_removed_child_differs(self):
        self.assertNotEqual(canonical(FP), canonical(FP.replace('(size 1 1)', '(size 1 1) (thickness 0.15)')))
        self.assertNotEqual(canonical(FP), canonical(FP.replace('\t(uuid "a")\n', '')))

    def test_quoted_parentheses_and_escapes(self):
        self.assertEqual(canonical('(a "x (y" "q\\"(")'), '(a "x (y" "q\\"(")')

    def test_malformed_input_refused(self):
        for bad in ('(a', 'a)', '(a) (b)', '(a "x)'):
            with self.assertRaises(ValueError):
                canonical(bad)


if __name__ == '__main__':
    unittest.main()
