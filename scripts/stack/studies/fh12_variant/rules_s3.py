"""FH12 land clearance stage 2 (DS-287, brief Revision 2, DS-290, DS-291): the two FH12 rules for the stage 3 copies.

Behind the explicit --stage3 argument (no argument: nothing written). For each board key, reads the stage 3 copy
.circuit-cache/fh12s3-<id>/ (never written), and writes .circuit-cache/fh12s3r-<id>/: a byte copy of that tree whose
.kicad_dru keeps the existing rule text byte-equal and gains, at its end, one comment line and the two rules. O1, O3
and O5 have no rule file, so it is created ('(version 1)' plus the rules). EL carries no FH12 and gets none.

Rule 1: 0.20 mm between two pads of one FH12 footprint (A.Reference == B.Reference, memberOfFootprint('J7?????')).
Rule 2 (DS-291): 0.20 mm between an FH12 pad and a track segment or arc, with no courtyard condition. A Ground track
passing the end of a land row at 0.20 mm is therefore also allowed. Vias, zones, other footprints' pads, hole and
edge clearance and track to track keep their class clearance.
Asserts that 'J7?????' matches exactly the 124 FH12 references over the eight boards and no other footprint, that
every file of each rule copy except the .kicad_dru is byte-equal to its stage 3 copy, and writes the hash list
.circuit-cache/fh12s3r-boards.sha256 (paths relative to .circuit-cache, as stage3/boards.sha256).
Usage: rules_s3.py --stage3 OUT_JSON"""
import fnmatch
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
KEYS = {'K': 'osc-core', 'JL': 'osc-jack-left', 'JR': 'osc-jack-right', 'P': 'osc-control',
        'EL': 'osc-stage-optical', 'O1': 'osc-octave-1', 'O3': 'osc-octave-3', 'O5': 'osc-octave-5'}
PATTERN = 'J7?????'
LAND_GAP = 0.20
RECORD = ('circuit-dev-resources:distributor-captures/jlcpcb-web/zudo-led-block-a7-20261122/jlc-pcb-capabilities.html.gz',
          'e968a533fbf4aaadd2ac86f1db320a09eda3b1f86ed8fd20b95a42e81267a2bb')
COMMENT = ('# DS-290 FH12 lands: land gap 0.20 mm (0.3 mm lands at 0.5 mm pitch, Hirose FH12 catalogue p. 11 land, '
           'footprints/kicad/zudo-osc-hole-field.pretty/Hirose_FH12-*S-0.5SH_Horizontal); fabricator record '
           f'{RECORD[0]} SHA-256 {RECORD[1]}, row "Min. track width and spacing (2 oz) Multilayer: 0.15 / 0.15 mm '
           '(6 / 6 mil)" and row "SMD pad to pad clearance (different nets) 0.15mm"; a planning basis, no fabricator '
           'selected, nothing ordered')
RULE1 = ('(rule "fh12 same-footprint lands" (condition "A.Type == \'Pad\' && B.Type == \'Pad\' && '
         f'A.Reference == B.Reference && A.memberOfFootprint(\'{PATTERN}\')") (constraint clearance (min 0.20mm)))')


RULE2 = ('(rule "fh12 land to track" (condition "A.Type == \'Pad\' && A.memberOfFootprint(\'' + PATTERN + '\') && '
         '(B.Type == \'Track\' || B.Type == \'Arc\')") (constraint clearance (min 0.20mm)))')


FP = re.compile(r'\(footprint "([^"]+)"(.*?)\(property "Reference" "([^"]+)"', re.S)


def refs_of(pcb):
    out = {}
    for m in FP.finditer(pcb.read_text()):
        out[m[3]] = m[1]
    return out


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(out_json):
    matched, fh12 = {}, {}
    for key, kid in KEYS.items():
        refs = refs_of(ROOT / '.circuit-cache' / f'fh12s3-{kid}' / f'{kid}.kicad_pcb')
        matched[key] = sorted(r for r in refs if fnmatch.fnmatchcase(r, PATTERN))
        fh12[key] = sorted(r for r, lib in refs.items() if 'Hirose_FH12' in lib)
    n_match = sum(len(v) for v in matched.values())
    exact = all(matched[k] == fh12[k] for k in KEYS) and n_match == 124
    rec = {'pattern': PATTERN, 'matched': n_match, 'fh12_parts': sum(len(v) for v in fh12.values()),
           'pattern_matches_exactly_the_fh12_parts': exact, 'boards': {}}
    if not exact:
        rec['stop'] = 'the pattern does not match exactly the 124 FH12 references'
        Path(out_json).write_text(json.dumps(rec, indent=1) + '\n')
        print(rec['stop'])
        return 1
    for key, kid in KEYS.items():
        src = ROOT / '.circuit-cache' / f'fh12s3-{kid}'
        dst = ROOT / '.circuit-cache' / f'fh12s3r-{kid}'
        if dst.exists():
            shutil.rmtree(dst)
        shutil.copytree(src, dst)
        dru = dst / f'{kid}.kicad_dru'
        row = {'refs': len(fh12[key])}
        if fh12[key]:
            before = dru.read_bytes() if dru.exists() else None
            head = before if before is not None else b'(version 1)\n'
            if not head.endswith(b'\n'):
                head += b'\n'
            text = '\n'.join([COMMENT, RULE1, RULE2]) + '\n'
            dru.write_bytes(head + text.encode())
            row.update({'rule_file': 'created' if before is None else 'appended',
                        'existing_text_byte_equal_ahead': before is None or dru.read_bytes()[:len(before)] == before,
                        'rules_added': 2, 'sha256': sha(dru)})
        else:
            row['rule_file'] = 'none (no FH12)'
        others = sorted(str(p.relative_to(dst)) for p in dst.rglob('*') if p.is_file() and p.suffix != '.kicad_dru')
        srcs = sorted(str(p.relative_to(src)) for p in src.rglob('*') if p.is_file() and p.suffix != '.kicad_dru')
        row['other_files'] = len(others)
        row['other_files_byte_equal'] = others == srcs and all(sha(dst / f) == sha(src / f) for f in others)
        row['kicad_pcb_sha256'] = sha(dst / f'{kid}.kicad_pcb')
        row['kicad_pcb_byte_equal_to_stage3'] = row['kicad_pcb_sha256'] == sha(src / f'{kid}.kicad_pcb')
        rec['boards'][key] = row
    cache = ROOT / '.circuit-cache'
    lines = sorted(f'{sha(p)}  {p.relative_to(cache)}' for kid in KEYS.values()
                   for p in (cache / f'fh12s3r-{kid}').rglob('*') if p.is_file())
    (cache / 'fh12s3r-boards.sha256').write_text('\n'.join(sorted(lines, key=lambda x: x[66:])) + '\n')
    rec['hash_list'] = {'path': '.circuit-cache/fh12s3r-boards.sha256', 'entries': len(lines),
                        'sha256': sha(cache / 'fh12s3r-boards.sha256')}
    rec['rule1'], rec['rule2'], rec['comment'] = RULE1, RULE2, COMMENT
    Path(out_json).write_text(json.dumps(rec, indent=1) + '\n')
    print(json.dumps({k: v.get('rule_file') for k, v in rec['boards'].items()}), rec['hash_list'])
    return 0 if all(v['other_files_byte_equal'] and v['kicad_pcb_byte_equal_to_stage3']
                    and v.get('existing_text_byte_equal_ahead', True)
                    for v in rec['boards'].values()) else 1


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] != '--stage3':
        print('rules_s3.py: pass --stage3 to write the FH12 rules into copies of the stage 3 boards; nothing written')
        sys.exit(0)
    sys.exit(main(sys.argv[2]))
