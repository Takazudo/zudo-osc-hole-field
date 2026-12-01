"""Via-site census (DS-311) stage 0: name each board's copy, check it against its hash line, and say how the stage 2b
legality applies to it. Host python; reads verify_inputs.py's record, the oracle records and the copies' rule files.

Usage: stage0.py INPUTS.json ORACLE_DIR START_COMMIT OUT.json
Unvalidated draft tooling.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import via_legality as V  # noqa: E402

ROOT = Path(__file__).resolve().parents[4]
NAMES = {'jr': 'osc-jack-right', 'jl': 'osc-jack-left', 'k': 'osc-core', 'p': 'osc-control', 'el': 'osc-stage-optical'}
ALTERNATIVES = {
    'jr': [{'copy': 'mount-agnd/boards/mntra-osc-jack-right', 'why_not': 'refilled scratch copy of the DS-304 refill check, not a candidate'},
           {'copy': 'jr-pilot2/branch-a, branch-b', 'why_not': 'pilot results carrying study copper; the brief names the pilot base mnta'}],
    'jl': [{'copy': 'mount-agnd/boards/mntra-osc-jack-left', 'why_not': 'refilled scratch copy of the DS-304 refill check, not a candidate'}],
    'k': [],
    'p': [{'copy': 'clt-pad-trim/boards/cltpt4-osc-control', 'why_not': 'later (DS-308) but its FH12 mounting pads are unconnected-(...), '
                                                                     'not AGND, so it is not a mount-AGND candidate'},
          {'copy': 'mount-agnd/boards/mntra-osc-control', 'why_not': 'refilled scratch copy of the DS-304 refill check, not a candidate'}],
    'el': [{'copy': 'mount-agnd/boards/mntp-osc-stage-optical', 'why_not': 'qualifies (the cut EL board beside the AGND EL schematic, DS-304); '
                                                                         'the later copy is taken, as the brief says'}],
}
TAKEN_NOTE = {'el': 'cltptm-osc-stage-optical (DS-308) is mntp with the CLT socket pads shortened 0.07 mm; the clt-pad-trim study '
                    'records mntp as its baseline. EL has no FH12 part, so it has no mounting pad to put on AGND.'}


def main(inputs_p, odir, start, out_p):
    inp = json.loads(Path(inputs_p).read_text())
    boards = {}
    stop = []
    for b, name in NAMES.items():
        c = inp['copies'][b]
        d = ROOT / '.circuit-cache' / f'via-census-{b}'
        dru = d / f'{name}.kicad_dru'
        rules = V.Rules.load(d / f'{name}.kicad_pro', dru)
        dump = json.loads((Path(odir) / f'oracle-{b}.json').read_text())
        site = V.Site(dump, rules)
        fh12 = len(site.fh12_refs)
        mp = sorted({p['net'] for p in dump['pads'] if V.is_fh12(p['ref']) and p['pad'].startswith('MP')})
        terms = {
            'class via and stub width': 'from the copy .kicad_pro net classes: ' + ', '.join(
                f"{k} {v['via_diameter_mm']}/{v['via_drill_mm']} via, {v['track_width_mm']} track, {v['clearance_mm']} clearance" for k, v in rules.classes.items()),
            'keep-outs': f"{sum(k['vias'] for k in dump['keepouts'])} rule areas forbid vias, "
                         f"{sum(k['tracks'] for k in dump['keepouts'])} forbid tracks ({len(dump['keepouts'])} rule areas)",
            'FH12 land row': f'{fh12} FH12 parts; track to land {rules.fh12_track} mm from the copy .kicad_dru' if fh12 else 'no FH12 part; the term has no object',
            '-12V fill': site.fill_term,
            'holes and outline': f'hole clearance {rules.hole_cl}, hole to hole {rules.hole_hole}, outline {rules.edge_cl} mm (.kicad_pro)',
            'copper layers': dump['layers'],
        }
        if fh12 and rules.fh12_track is None:
            stop.append(f'{b}: FH12 parts without the land-to-track rule')
        boards[b] = {'board': name, 'copy': str(d.relative_to(ROOT)), 'durable_folder': c['durable_folder'], 'hash_list': c['hash_list'],
                     'hash_list_sha256': c['hash_list_sha256'], 'hash_line': c['board_hash_line'], 'entries': c['entries'],
                     'equal_to_hash_lines': c['equal'], 'fh12_mounting_pad_nets': mp, 'alternatives': ALTERNATIVES[b],
                     'note': TAKEN_NOTE.get(b), 'legality_terms': terms,
                     'copper_on_board': {'tracks': len({t['uuid'] for t in dump['tracks']}), 'vias': len(dump['vias'])}}
        if not c['equal']:
            stop.append(f'{b}: copy differs from its hash line')
        if fh12 and mp != ['AGND']:
            stop.append(f'{b}: FH12 mounting pads not all on AGND ({mp})')
    res = {'schema_version': 1, 'brief': 'mc04-via-site-census-brief-20261201.md Revision 1 (DS-311)', 'status': 'UNVALIDATED DRAFT; read only',
           'start_commit': start,
           'start_note': 'regen-all.sh changed four tracked schematic exports; they were committed (5f99e031, 58eec9bf) before any task edit, '
                         'and the start commit is recorded after them. The brief is at 21534ed1.',
           'lock': inp['lock'], 'boards': boards,
           'legality_application': 'The stage 2b terms apply on all five boards with their own rule values. The one term that differs in '
                                   'object is the -12V fill: JR and JL have a -12V In3.Cu fill and the term applies as in the pilot; K, P '
                                   'and EL have no -12V fill, and a -12V pin takes a stub-end via as the pilot gives +5V and every other '
                                   'net. The pilot\'s degenerate own-axis for a one-pad part (no other pad, so no direction) is kept as '
                                   'copied and counted per board.',
           'stops': stop}
    Path(out_p).write_text(json.dumps(res, indent=1) + '\n')
    print('stage 0', 'STOP ' + '; '.join(stop) if stop else 'no STOP', {b: (x['hash_line'][:12], x['fh12_mounting_pad_nets']) for b, x in boards.items()})
    sys.exit(1 if stop else 0)


if __name__ == '__main__':
    main(*sys.argv[1:5])
