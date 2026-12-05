"""DS-282 record correction 1: the per-part front-face height-class list of the JL and JR candidates (the DS-281
placements), with the adoption-gate counts. The class, flags and gate of each part come from the DS-277 heights.json
of its board (heights.py); the face comes from the oracle extract of the candidate. No placement is run.
Categories: A, B, C, C unregistered, D, D identity unbound (unbound R0603); the gated ones carry the adoption gate.
Host python. Usage: front_classes_282.py RUN277_DIR RUN281_DIR OUT.json"""
import hashlib
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402

CATS = ('A', 'B', 'C', 'C unregistered', 'D', 'D identity unbound')


def category(h):
    if h['class'] == 'C' and any(f.startswith('unregistered') for f in h['flags']):
        return 'C unregistered'
    if h['class'] == 'D' and 'identity unbound' in h['flags']:
        return 'D identity unbound'
    return h['class']


def main(run277, run281, out):
    run277, run281 = Path(run277), Path(run281)
    res = {'decision': 'DS-282', 'correction': 'review finding 1 (mc04-front-replace-result-review-20261130.md)',
           'rule': __doc__.split('Host python')[0].strip(),
           'status': 'record of the unvalidated DS-281 candidates; heights ASSUMED where no figure is recorded; physical fit NOT RUN',
           'boards': {}}
    for b in C.BOARDS:
        H = {r['ref']: r for r in C.jload(run277 / b / 'heights.json')['parts']}
        after = run281 / b / 'after.json'
        rows = []
        for f in C.jload(after)['footprints']:
            r = f['ref']
            if not r or r not in H or f['back']:
                continue
            h = H[r]
            rows.append({'ref': r, 'mpn': h.get('mpn'), 'package': h['package'], 'class': h['class'], 'category': category(h),
                         'height_mm': h['height_mm'], 'face_today': h['face_today'], 'adoption_gate': h['adoption_gate_if_front']})
        rows.sort(key=lambda x: x['ref'])
        cnt = Counter(x['category'] for x in rows)
        gated = [x for x in rows if x['adoption_gate']]
        res['boards'][b] = {
            'candidate_extract': str(after), 'candidate_extract_sha256': hashlib.sha256(after.read_bytes()).hexdigest(),
            'front_parts': len(rows), 'front_parts_today': sum(1 for x in H.values() if x['face_today'] == 'front'),
            'by_category': {c: cnt.get(c, 0) for c in CATS}, 'gated': len(gated),
            'gated_mpns': sorted({x['mpn'] or 'unbound ' + x['package'] for x in gated}),
            'moved_to_front': sorted(x['ref'] for x in rows if x['face_today'] != 'front'),
            'parts': rows}
    C.write(out, res)
    print({b: (v['front_parts'], v['by_category'], v['gated']) for b, v in res['boards'].items()})


if __name__ == '__main__':
    main(*sys.argv[1:4])
