"""DS-352 (brief Addendum 9) desk step: the 22 S3 jack inputs and their tip-normal (TN) pads, read only.

Usage: python3 scripts/stack/studies/s3_gate4/desk_tn.py OUT_JSON   (repository root)

For each TIE_INPUT net of the A7 order: the jack, the cell variant behind its input fault switch and what the
buffered input feeds, the net on pad TN today, the TN evidence in the WQP518MA owner bundle, the standard rules that
bear on a ground normal, and how many other jack inputs leave TN open. Exit status 2 (STOP) when a TN pad of the 22
already carries a signal net. Reads the specification; changes nothing.
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT), str(ROOT / 'scripts/checks')]
import io_partition60 as ip  # noqa: E402

A7 = ROOT / 'scripts/stack/studies/s3_a7_dryrun/records/a7-dryrun.json'
BUNDLE = ROOT / '.claude/skills/component-qingpu-wqp518ma'
STANDARD = ROOT / 'design/standard/electrical-standard.json'
GROUND_NETS = ('AGND', 'GND')
# TMUX7412F channel 1: source S1 pad 1 faces the jack, drain D1 pad 16 the local circuit (cell input_fault_switch)
S_TO_D = {'1': '16'}


def cell_of(role):
    return role.split(':')[0]


def main(out):
    fam, inst = ip.specification()
    pk, nets, _, units = ip.source_data(fam, inst)
    byfam = {f.name: f for f in fam}
    value = {}
    for u in units:
        part = next((p for p in byfam[pk[u['ref']]['family']].parts if p.key == u['key']), None)
        value[u['ref']] = part.value if part else None
    unit_of = collections.defaultdict(list)
    for u in units:
        unit_of[u['ref']].append(u)

    def other_end(ref, net):
        """The net on the other terminal of a two-terminal part with one terminal on net."""
        ends = [n for u in unit_of[ref] for n in u['pins'].values()]
        if len(ends) != 2 or net not in ends:
            raise ValueError(f'{ref}: expected two terminals, one on {net}; got {ends}')
        return ends[1] if ends[0] == net else ends[0]

    def members(net, skip=()):
        return [{'ref': x['ref'], 'pin': x['pin'], 'role': x['role'], 'value': value.get(x['ref'])}
                for x in nets.get(net, []) if x['ref'] not in skip]

    a7 = json.loads(A7.read_text())
    tie_in = sorted(p['net'] for l in a7['links'] for p in l['positions'] if p.get('class') == 'TIE_INPUT')
    jacks = {u['ref']: u for u in units if pk[u['ref']]['symbol'] == 'WQP518MA'}

    def fault_switch(tip):
        return next((x for x in nets.get(tip, []) if x['role'].endswith('input_fault_switch:U')), None)

    rows, stop = [], []
    for net in tie_in:
        j = next(x for x in nets[net] if x['pin'] == 'T' and x['ref'] in jacks)
        ju = jacks[j['ref']]
        tn = ju['pins'].get('TN')
        if tn is not None and tn not in GROUND_NETS:
            stop.append(f"{j['ref']} TN carries {tn}")
        sw = fault_switch(net)
        sw_unit = next(u for u in unit_of[sw['ref']] if u['unit'] == sw['unit'])
        if sw['pin'] not in S_TO_D:
            raise ValueError(f"{sw['ref']}: the tip {net} is on pad {sw['pin']}, not on S1 (cell input_fault_switch)")
        protected = sw_unit['pins'][S_TO_D[sw['pin']]]
        cell = sorted({cell_of(x['role']) for x in nets[protected] if x['ref'] != sw['ref']})
        row = {'net': net, 'jack': j['ref'], 'jack_role': ju['role'], 'tn_net': tn or 'unconnected',
               'fault_switch': sw['ref'], 'protected_net': protected, 'cell': cell}
        if cell == ['high_impedance_input']:
            lim = next(x for x in nets[protected] if x['role'].endswith('high_impedance_input:R_LIMIT'))
            sense = other_end(lim['ref'], protected)
            clamp = next((x for x in nets[sense] if x['role'].endswith('high_impedance_input:D')), None)
            amp = next(x for x in nets[sense] if x['role'].endswith('high_impedance_input:A'))
            au = next(u for u in unit_of[amp['ref']] if u['unit'] == amp['unit'])
            buffered = next(n for k, n in au['pins'].items() if n not in (sense, '+12V', '-12V', 'AGND', None))
            row.update({'variant': 'precision' if clamp and (value.get(clamp['ref']) or '').startswith('BAV199') else 'base',
                        'sense_net': sense, 'clamp': clamp and value.get(clamp['ref']),
                        'follower': {'ref': amp['ref'], 'mpn': value.get(amp['ref']), 'gain': 1.0,
                                     'output': buffered},
                        'feeds': [m for m in members(buffered, skip=(amp['ref'],))]})
        elif cell == ['summing_node_input']:
            r_in = next(x for x in nets[protected] if x['role'].endswith('summing_node_input:R_IN'))
            s = other_end(r_in['ref'], protected)
            row.update({'variant': 'base', 'sum_net': s, 'r_in': value.get(r_in['ref']), 'feeds': members(s, skip=(r_in['ref'],))})
        rows.append(row)

    input_jacks = {r: u for r, u in jacks.items() if fault_switch(u['pins']['T'])}
    others = [u for r, u in input_jacks.items() if u['pins']['T'] not in tie_in]
    tn_other = collections.Counter('open' if u['pins'].get('TN') is None else
                                   ('ground' if u['pins']['TN'] in GROUND_NETS else 'signal') for u in others)
    tn_all = collections.Counter('open' if u['pins'].get('TN') is None else u['pins']['TN'] for u in jacks.values())

    std = json.loads(STANDARD.read_text())
    sig = std['signals']
    pinmap = json.loads((BUNDLE / 'pin-map.json').read_text())['pin_maps'][0]
    facts = {f['fact_id']: f for f in json.loads((BUNDLE / 'facts.json').read_text())['facts']}
    src = {s['source_id']: s for s in json.loads((BUNDLE / 'sources.json').read_text())['sources']}
    tn_pin = next(p for p in pinmap['pins'] if p['symbol_pin'] == 'TN')
    res = {
        'status': 'DESK STEP (DS-352, Addendum 9); read only; specification as generated; unvalidated draft',
        'inputs': len(rows), 'stop': stop,
        'cells': dict(collections.Counter('+'.join(r['cell']) + '/' + r.get('variant', '?') for r in rows)),
        'rows': rows,
        'tn_evidence': {
            'verdict': 'UNSOURCED',
            'bundle_pin_map': {'pin_map_id': pinmap['pin_map_id'], 'TN': tn_pin, 'reviewed_by': pinmap['reviewed_by']},
            'bundle_fact': {k: facts['fact-wqp-pinout'][k] for k in ('fact_id', 'value', 'verdict', 'provenance', 'locator')},
            'family_drawing': {
                'source_id': 'src-wqp-family-drawing', 'sha256': src['src-wqp-family-drawing']['sha256'],
                'retained_path': src['src-wqp-family-drawing']['retained_path'],
                'reads': 'PJ398SM family drawing (Thonkiconn, not the exact WQP518MA): SCHEMATIC shows a switched '
                         'tip with terminals 1, 2, 3; SPECIFICATION 2 contact resistance <= 0.03 Ohm. Family only; '
                         'the bundle does not map these terminals to the WQP518MA pads, so neither the TN function '
                         'nor the figure is adopted for the exact part'},
            'contact_resistance_for_the_victim_case': '0.05 Ohm ASSUMED (no exact-part figure; above the family '
                                                      '0.03 Ohm, which gives the larger capacitive term)'},
        'standard': {
            'no_inter_module_normals': {'value': sig['no_inter_module_normals'],
                                        'bears': 'no: it forbids normalling one module from another; a TN to AGND '
                                                 'is a local ground normal and carries no other module signal'},
            'jack_switch_contacts': {'value': sig['jack_switch_contacts'],
                                     'bears': 'yes: the standard declares jack switch contacts unused; TN to AGND '
                                              'uses the switch contact, so the fix needs this rule changed or an '
                                              'exception through the standard owner'},
            'input_fault_switch': 'TN to AGND grounds the jack side (S1) of the fault switch with no plug; the cell '
                                  'notes say GND must stay connected with patch sleeves; no rule found against a '
                                  'grounded S1',
            'high_impedance_input': 'R_PD 100 kOhm to AGND at PROTECTED stays; with TN to AGND the unpatched input '
                                    'reads 0 V as today (through the switch on resistance), so the cell function is '
                                    'unchanged on paper'},
        'other_jack_inputs': {'input_jacks_total': len(input_jacks), 'others': len(others),
                              'others_by_tn': dict(tn_other)},
        'all_wqp518ma_tn': dict(tn_all),
    }
    Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False) + '\n')
    print(json.dumps({k: res[k] for k in ('inputs', 'stop', 'cells', 'other_jack_inputs', 'all_wqp518ma_tn')}, indent=1))
    if stop:
        print('STOP: a TN pad already carries a signal net:', '; '.join(stop), file=sys.stderr)
        sys.exit(2)


if __name__ == '__main__':
    main(sys.argv[1])
