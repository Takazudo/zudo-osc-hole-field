"""prepare_source_planes restores owner copper with replace_spans (8cc8f7d3); it must equal the old per-block loop."""
import random,unittest
from scripts.pcbgen.uuid_tools import replace_spans,top_level_spans


def per_block(text,replacements):
    # The restore loop before 8cc8f7d3, kept here as the reference.
    for start,end,block in reversed(replacements):text=text[:start]+block+text[end:]
    return text


class RestoreTests(unittest.TestCase):
    def test_one_pass_equals_the_per_block_loop(self):
        rng=random.Random(322)
        for _ in range(200):
            items=[f'\t(segment (start {i} 0) (end {i} 1) (uuid "{i:08d}"))\n' for i in range(rng.randint(0,40))]
            text='(kicad_pcb\n'+''.join(items)+')\n'
            spans=list(top_level_spans(text))
            replacements=[(a,b,'(segment'+' x'*rng.randint(0,9)+')') for a,b in spans if rng.random()<.7]
            self.assertEqual(replace_spans(text,replacements),per_block(text,replacements))

    def test_prepare_source_planes_uses_the_one_pass_restore(self):
        from pathlib import Path
        source=(Path(__file__).with_name('prepare_source_planes.py')).read_text()
        self.assertIn('text=replace_spans(text,replacements)',source)
        self.assertNotIn('for start,end,block in reversed(replacements)',source)


if __name__=='__main__':unittest.main()
