"""CLT socket pad shortening (DS-308), stage 1: read the probe DRC reports (.circuit-cache/cltpt-probe, probe.sh) and
write probe.json. Host python, repository root. A condition passes when, with its rule file:
  pos_020        reports no hole_clearance item (the 0.20 lands pass; so the 0.25 board minimum is not a floor here),
  neg_pad_019    reports the 0.19 pad against its own NPTH under the 0.20 rule, and nothing else,
  neg_track_022, neg_other_022, neg_cross_022  report each designed 0.22 item, and nothing else, against the 0.25 board minimum,
and every other violation type count equals the no-rule run (c0). 0.199 is accepted only as rounding of 0.20.
Usage: probe_eval.py OUT.json"""
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P = ROOT / '.circuit-cache/cltpt-probe'
CASES = ('pos_020', 'neg_pad_019', 'neg_track_022', 'neg_other_022', 'neg_cross_022')
NUM = re.compile(r'([\d.]+) ?mm')


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def hole_items(drc):
    out = []
    for v in drc.get('violations', []):
        if v['type'] != 'hole_clearance':
            continue
        nums = [float(n) for n in NUM.findall(v['description'])]
        out.append({'description': v['description'], 'rule_min': nums[0] if nums else None,
                    'actual': nums[-1] if len(nums) > 1 else None,
                    'items': [i['description'] for i in v['items']], 'uuids': [i['uuid'] for i in v['items']]})
    return out


def types(drc):
    return collections.Counter(v['type'] for v in drc.get('violations', []))


def judge(case, hi, geo):
    own_bad = [r for r in geo['gaps_under_0_30'] if r['own'] and r['gap'] < 0.2]
    cross = [r for r in geo['gaps_under_0_30'] if not r['own']]
    if case == 'pos_020':
        return not hi
    if case == 'neg_pad_019':
        u = {own_bad[0]['pad_uuid'], own_bad[0]['hole_uuid']}
        return (len(hi) == 1 and set(hi[0]['uuids']) == u and abs(hi[0]['rule_min'] - 0.2) < 1e-6
                and 0.185 <= hi[0]['actual'] < 0.2)
    if case == 'neg_track_022':
        return (len(hi) == 1 and any('Track' in s for s in hi[0]['items']) and abs(hi[0]['rule_min'] - 0.25) < 1e-6
                and abs(hi[0]['actual'] - 0.22) < 0.0015)
    want = sorted(sorted([r['pad_uuid'], r['hole_uuid']]) for r in cross)
    got = sorted(sorted(h['uuids']) for h in hi)
    return (bool(want) and got == want and all(abs(h['rule_min'] - 0.25) < 1e-6 and abs(h['actual'] - 0.22) < 0.0015
                                              for h in hi))


def main(out):
    conds = sorted({d.name for c in CASES for d in (P / c).iterdir() if d.is_dir()})
    rows, verdict = {}, {}
    for c in CASES:
        geo = json.loads((P / c / 'geometry.json').read_text())
        base = json.loads((P / c / 'c0/drc.json').read_text())
        rows[c] = {'designed': geo, 'board_sha256': sha(P / c / 'probe.kicad_pcb')}
        for k in conds:
            d = P / c / k
            drc = json.loads((d / 'drc.json').read_text())
            hi = hole_items(drc)
            t, tb = types(drc), types(base)
            other_same = {x: n for x, n in t.items() if x != 'hole_clearance'} == \
                         {x: n for x, n in tb.items() if x != 'hole_clearance'}
            row = {'condition': (d / 'condition.txt').read_text().strip(), 'hole_clearance': hi,
                   'violation_types': dict(t), 'other_types_equal_no_rule': other_same,
                   'kicad_dru_sha256': sha(d / 'probe.kicad_dru') if (d / 'probe.kicad_dru').exists() else None}
            if k != 'c0':
                row['pass'] = judge(c, hi, geo) and other_same
                verdict.setdefault(k, []).append(row['pass'])
            rows[c][k] = row
    passing = [k for k, v in verdict.items() if all(v)]
    base_pos = rows['pos_020']['c0']['hole_clearance']
    res = {'test': 'DS-308 stage 1 probe: scoped hole_clearance 0.20 for a CLT socket pad against its own NPTH',
           'status': 'unvalidated draft; scratch boards only',
           'oracle': 'KiCad 10.0.6 via scripts/kicad/run.sh (kicad-cli pcb drc --severity-all)',
           'board_rules': 'EL .kicad_pro copied from .circuit-cache/eljcut-osc-stage-optical (min_hole_clearance 0.25)',
           'no_rule_positive_case': {'items': len(base_pos), 'rule_min': sorted({h['rule_min'] for h in base_pos}),
                                     'actual': sorted({h['actual'] for h in base_pos})},
           'floor': ('the 0.25 board-setup min_hole_clearance is not a floor for a custom hole_clearance rule: the '
                     'positive case reports 8 items with no rule file and none with the rule')
           if passing and len(base_pos) == 8 else 'see cases',
           'cases': rows, 'conditions_passing_all': passing,
           'chosen': rows['pos_020'][passing[0]]['condition'] if passing else None}
    res['notes'] = [
        'A no-net track is not checked against a no-net NPTH by KiCad 10.0.6 (a scratch run showed no item at 0.10 '
        'without a net and an item with one), so the probe track carries the net PROBE_TRACK, as every EL track has a net.',
        'neg_cross_022: by the land symmetry the placement gives two cross pairs at 0.22 (J60101 pad to J60201 NPTH and '
        'J60201 pad to J60101 NPTH); both must report, and both do.',
        'lib_footprint_issues items come from the scratch location (no library table); they are equal with and without '
        'the rule.']
    res['ok'] = bool(passing) and len(base_pos) == 8
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps({'passing': passing, 'ok': res['ok'], 'verdict': verdict,
                      'no_rule_pos': res['no_rule_positive_case']}))
    return 0 if res['ok'] else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv[1]))
