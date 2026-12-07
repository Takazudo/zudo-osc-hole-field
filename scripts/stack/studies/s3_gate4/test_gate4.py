"""Helpers of the gate-4 scratch study on synthetic links (no harness baseline needed)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gate4 as g  # noqa: E402


def link(lid, *items):
    """'G' ground, 'U' unused, 'P' spare, or (net, class[, led])."""
    pos = []
    for i, x in enumerate(items, 1):
        if x in ('G', 'U', 'P'):
            pos.append({'pos': i, 'kind': {'G': 'ground', 'U': 'unused', 'P': 'spare'}[x]})
        else:
            p = {'pos': i, 'kind': 'signal', 'net': x[0], 'class': x[1], 'site': 's'}
            if len(x) > 2:
                p['led'] = x[2]
            pos.append(p)
    return {'id': lid, 'circuits': len(pos), 'positions': pos}


class Spaced(unittest.TestCase):
    def test_ground_lands_between_the_pair_when_the_unused_position_is_after_it(self):
        lk = link('x', ('a', 'ANALOGUE'), 'G', ('b', 'ANALOGUE'), 'U')
        self.assertEqual(g.order_string(g.spaced(lk, 1, 3)), 'S__S')

    def test_ground_lands_between_the_pair_when_the_unused_position_is_before_it(self):
        lk = link('x', 'G', 'U', ('a', 'LOGIC'), ('b', 'LOGIC'), 'G')
        out = g.spaced(lk, 3, 4)
        self.assertEqual(g.order_string(out), '_S_S_')
        self.assertEqual([p['net'] for p in out['positions'] if p['kind'] == 'signal'], ['a', 'b'])


class T5(unittest.TestCase):
    def test_three_grounds_meet_t5_and_two_do_not(self):
        ok = link('x', ('c', 'CLIP', 'D1'), 'G', 'U', 'G', ('a', 'ANALOGUE'))
        bad = link('x', ('c', 'CLIP', 'D1'), 'G', 'U', ('a', 'ANALOGUE'))
        self.assertEqual(g.t5_errors(ok['positions']), [])
        self.assertEqual(len(g.t5_errors(bad['positions'])), 1)

    def test_a_spare_position_counts_as_clear_spacing_and_has_its_own_mark(self):
        lk = link('x', ('c', 'CLIP', 'D1'), 'G', 'P', 'U', ('a', 'ANALOGUE'))
        self.assertEqual(g.t5_errors(lk['positions']), [])
        self.assertEqual(g.order_string(lk), 'S_,.S')

    def test_led_lines_are_exempt_and_do_not_count_as_spacing(self):
        lk = link('x', ('c', 'CLIP', 'D1'), 'G', ('l', 'LED', 'D2'), 'G', ('a', 'ANALOGUE'))
        self.assertEqual(len(g.t5_errors(lk['positions'])), 1)


class MaxRatio(unittest.TestCase):
    def test_links_without_a_scored_pair_are_left_out(self):
        self.assertEqual(g.max_ratio({'a': {'ratio': None}, 'b': {'ratio': 0.5}}), 0.5)
        self.assertIsNone(g.max_ratio({'a': {'ratio': None}}))


class MoveClipPairs(unittest.TestCase):
    def test_fails_clearly_without_a_contiguous_unused_run(self):
        src = link('s', 'G', ('c1', 'CLIP', 'D1'), ('c2', 'CLIP', 'D1'), 'G')
        dst = link('d', ('a', 'ANALOGUE'), 'U', 'G', 'U', 'G', 'U', 'G', 'U')
        with self.assertRaisesRegex(ValueError, 'no contiguous run of 2 unused'):
            g.move_clip_pairs({'s': src, 'd': dst}, 's', 'd')

    def test_moves_into_a_run_that_meets_t5_and_leaves_grounds(self):
        src = link('s', 'G', ('c1', 'CLIP', 'D1'), ('c2', 'CLIP', 'D1'), 'G')
        dst = link('d', 'G', ('a', 'ANALOGUE'), 'G', 'U', 'U', 'U', 'U', 'U', 'U', 'U', ('b', 'ANALOGUE'), 'G')
        s2, d2, pref = g.move_clip_pairs({'s': src, 'd': dst}, 's', 'd')
        self.assertEqual(g.order_string(s2), '____')
        self.assertEqual([p['pos'] for p in d2['positions'] if p.get('class') == 'CLIP'], [6, 7])
        self.assertEqual(g.t5_errors(d2['positions']), [])
        self.assertEqual(pref, [])
        self.assertEqual(src['positions'][1]['class'], 'CLIP')


if __name__ == '__main__':
    unittest.main()
