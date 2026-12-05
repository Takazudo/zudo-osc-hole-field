"""DS-294 (2): P scratch check result, read only. Reads the two DRC reports of run_p_strip.sh (P rule copy with every
track, via and zone removed; without and with the FH12 rules) and, for the P rule copy as it is, the stage 3 and rule
copy reports, to record the void-copper effects against the P rip-up.
Acceptance: same-footprint FH12 clearance items 389 without the rules and 0 with them; clearance under the cap in both;
every other type the same count in both; every remaining clearance item listed with its kind. Still capped after
stripping is a STOP.
Usage: p_strip.py OUT.json   (exit 1 on a STOP or a failed row)"""
import json
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage2 as S  # noqa: E402

ROOT = S.ROOT
PS = S.S2 / 'p-strip'
OWN_COUNT = 389


def kind(v):
    if S.same_footprint(v):
        return 'two pads of one FH12'
    return ' / '.join(sorted(i['description'].split()[0] for i in v['items']))


def report(rep):
    c = Counter(v['type'] for v in rep['violations'])
    cl = [v for v in rep['violations'] if v['type'] == 'clearance']
    return {'types': dict(sorted(c.items())), 'clearance_at_cap': c.get('clearance', 0) >= S.cap_of(rep, 'clearance'),
            'same_footprint_items': sum(1 for v in cl if S.same_footprint(v)),
            'clearance_by_kind': dict(Counter(kind(v) for v in cl)),
            'clearance_items': [{'kind': kind(v), 'description': v['description'],
                                 'items': [i['description'] for i in v['items']]} for v in cl if not S.same_footprint(v)],
            'unconnected': len(rep['unconnected_items']), 'parity': len(rep['schematic_parity'])}


def fh12_refs(v):
    return sorted({i['description'].split(' of ')[-1].split()[0] for i in v['items'] if ' of J7' in i['description']})


def main(out):
    stops = []
    wo = json.loads((PS / 'drc-without.json').read_text())
    wi = json.loads((PS / 'drc-with.json').read_text())
    a, b = report(wo), report(wi)
    other = sorted((set(a['types']) | set(b['types'])) - {'clearance'})
    rows = {
        'same_footprint_389_without': a['same_footprint_items'] == OWN_COUNT,
        'same_footprint_0_with': b['same_footprint_items'] == 0,
        'clearance_under_cap_both': not a['clearance_at_cap'] and not b['clearance_at_cap'],
        'other_types_same_count': all(a['types'].get(t, 0) == b['types'].get(t, 0) for t in other),
        'unconnected_and_parity_same': a['unconnected'] == b['unconnected'] and a['parity'] == b['parity'] == 0,
        'remaining_clearance_listed_with_kind': not b['clearance_at_cap']}
    if a['clearance_at_cap'] or b['clearance_at_cap']:
        stops.append('P clearance still at the cap after stripping')
    if not all(rows.values()):
        stops.append('P scratch check: ' + ', '.join(k for k, v in rows.items() if not v))
    # the P rule copy as it is: void-copper effects, against the P rip-up
    base = json.loads((S.STAGE3_DRC / 'drc-P.json').read_text())
    rul = json.loads((S.FULL / 'run1' / 'drc-P.json').read_text())
    sb = {S.canon(v): v for v in base['violations'] if v['type'] == 'shorting_items'}
    sr = {S.canon(v): v for v in rul['violations'] if v['type'] == 'shorting_items'}
    new_short = [sr[k] for k in sorted(set(sr) - set(sb))]
    cr = {S.canon(v) for v in rul['violations'] if v['type'] == 'clearance'}
    relaxed = [v for v in base['violations'] if v['type'] == 'clearance' and S.canon(v) not in cr
               and not S.same_footprint(v)]
    conns = sorted({r for v in new_short + relaxed for r in fh12_refs(v)})
    void = {'shorting_items': {'stage3': len(sb), 'rules': len(sr),
                               'new': [' / '.join(i['description'] for i in v['items']) for v in new_short]},
            'relaxed_by_rule_2_not_same_footprint': [v['description'] + ' | ' + ' / '.join(i['description']
                                                     for i in v['items']) for v in relaxed],
            'clearance': {'stage3': 'at the 499 cap', 'rules': 'at the 499 cap',
                          'rules_by_kind': dict(Counter(kind(v) for v in rul['violations'] if v['type'] == 'clearance'))},
            'connectors': conns,
            'reading': 'void-copper effects (DS-294): old track copper whose net changed lies against FH12 pads; rule 2 '
                       'relaxes 11 pad-to-track items at 0.200-0.233 mm, which had masked 8 overlaps now listed as '
                       'shorting items; the capped clearance is pad-to-zone and void-copper items. Recorded against '
                       'the P rip-up at the start of the P routing brief; nothing changed here'}
    if len(conns) != 6:
        stops.append(f'void-copper record names {len(conns)} connectors, not six')
    res = {'decision': 'DS-294 (2): land clearance P scratch check, rule 1 shown on P with tracks, vias and zones '
                       'removed; unvalidated draft; Limits ASSUMED; nothing adopted; #318 HOLD',
           'stop': stops or None, 'acceptance': rows,
           'scratch': {'source': '.circuit-cache/fh12s3r-osc-control/osc-control.kicad_pcb (not written; checked '
                                 'against fh12s3r-boards.sha256 before and after)',
                       'removed': json.loads((PS / 'strip-with.json').read_text()),
                       'without_rules': '.circuit-cache/fh12pstrip-without/ (stage 3 rule file)',
                       'with_rules': '.circuit-cache/fh12pstrip-with/ (rule copy rule file)'},
           'without_rules': a, 'with_rules': b, 'p_rule_copy_void_copper': void}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(rows), 'connectors', conns, 'STOP: ' + '; '.join(stops) if stops else 'no STOP')
    return 1 if stops else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
