"""JR pilot 5 stage 0 record (brief Revision 1, DS-315; as pilots 3 and 4). Host python.

Usage: s0_assemble.py OUT_DIR START_COMMIT STAGE0.json
Checks: the base copy equals its lines of mount-agnd-boards.sha256 before and after; the allocation and the lock equal
their pins; pilot 2's records and the census record equal their pinned commits; the netlist exported from the copy's
schematic, without its date line and with the header's source folder read as pilot 2's (the only other byte that names
the exporting copy), equals pilot 2's stage 0 netlist; the base DRC (refilled copy) shows 0 parity items and
exactly the 14 known items_not_allowed of J701701, J701901 and J701801 against BCu-31, BCu-19 and BCu-1 as its error
items (the allowance, nothing else). The pilot 2 stage 0 items used by stage 2 (item 3 class vias, item 4 regions, item 6
counts, item 7 critical nets) are carried, with this run's M3 metrics in place of pilot 2's cache path; the M3 net set
regenerated here must equal pilot 2's. Exit 1 on a STOP. Unvalidated draft tooling.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
P2 = ROOT / 'scripts/stack/studies/jr_pilot2/stage0.json'
KNOWN = ('future-output-protection-BCu-31', 'future-output-protection-BCu-19', 'future-output-protection-BCu-1:')
KNOWN_FP = ('J701701', 'J701901', 'J701801')


def jl(p):
    return json.loads(Path(p).read_text())


def main(o, start, out):
    o = Path(o)
    p2 = jl(P2)
    b0, b1 = jl(o / 'inputs-before.json'), jl(o / 'inputs-after.json')
    net = (o / 'osc-jack-right.net').read_bytes()
    nodate = re.sub(rb'\n\s*\(date "[^"]*"\)', b'', net, count=1)
    want = p2['item1_base']['netlist']['sha256_without_date_line']
    netlist = {'sha256_raw': hashlib.sha256(net).hexdigest(), 'sha256_without_date_line': hashlib.sha256(nodate).hexdigest(),
               'pilot2_without_date_line': want}
    # The header (source "...") names the exporting copy's folder; pilot 2 exported from .circuit-cache/jr-pilot2-s0/base/.
    # With the date line left out and that one folder name read as pilot 2's, the bytes must hash to pilot 2's value.
    mapped = nodate.replace(b'/.circuit-cache/jr-pilot5-s0/base/', b'/.circuit-cache/jr-pilot2-s0/base/', 1)
    netlist['sha256_without_date_line_source_folder_as_pilot2'] = hashlib.sha256(mapped).hexdigest()
    netlist['source_line'] = re.search(rb'\(source "([^"]*)"\)', net).group(1).decode()
    netlist['differences_besides_date'] = 'the header source path only (jr-pilot5-s0 against jr-pilot2-s0)'
    netlist['equal'] = netlist['sha256_without_date_line_source_folder_as_pilot2'] == want
    drc = jl(o / 'drc-base/drc-summary.json')
    errs = drc['errors']
    known = [e for e in errs if e['type'] == 'items_not_allowed' and any(k in e['description'] for k in KNOWN)
             and all(any(f in i for f in KNOWN_FP) for i in e['items'])]
    allowance = {'error_items': len(errs), 'known_items_not_allowed': len(known), 'parity': drc['schematic_parity_issues'],
                 'per_type': drc['per_type'], 'other_errors': [e for e in errs if e not in known]}
    allowance['equal'] = len(errs) == 14 and len(known) == 14 and drc['schematic_parity_issues'] == 0
    met = jl(o / 'metrics.json')
    m3_here = sorted(r['net'] for r in met['M3']['parts'] if r['met'])
    m3_p2 = sorted(n['net'] for n in p2['item7_critical_nets']['jack_pot_nets_M3']['nets'])
    m3_ok = set(m3_p2) <= set(m3_here)
    counts = jl(o / 'counts.json')['boards'][0]
    stops = []
    for k, ok in (('base or pins or records before', b0['all_equal']), ('base or pins or records after', b1['all_equal']),
                  ('netlist', netlist['equal']), ('base DRC allowance', allowance['equal']), ('M3 nets', m3_ok)):
        if not ok:
            stops.append(k)
    res = {'schema_version': 1, 'brief': 'mc04-jr-pilot5-ground-fanout-brief-20261202.md Revision 1 (DS-315)',
           'status': 'stage 0; unvalidated draft; limits ASSUMED', 'start_commit': start,
           'inputs_before': b0, 'inputs_after': b1, 'netlist': netlist, 'base_drc': allowance,
           'm3_nets': {'pilot2': m3_p2, 'here_met': m3_here, 'pilot2_contained': m3_ok},
           'metrics_path': str((o / 'metrics.json').resolve().relative_to(ROOT)),
           'footprint_sheets': counts['footprint_sheets'],
           'counts': {k: v for k, v in counts.items() if k != 'footprint_sheets'},
           'carried_from_pilot2': 'item3_class_vias, item4_regions, item6_counts, item6_fh12, item7_critical_nets of '
                                  'scripts/stack/studies/jr_pilot2/stage0.json at 605351c0 (same base board and netlist)',
           'item3_class_vias': p2['item3_class_vias'], 'item4_regions': p2['item4_regions'], 'item6_counts': p2['item6_counts'],
           'item6_fh12': p2['item6_fh12'], 'item7_critical_nets': p2['item7_critical_nets'],
           'pilot5_recorded_not_used': {k: v for k, v in jl(o / 'extras.json').items() if k != 'exposed_pads'},
           'exposed_pads': jl(o / 'extras.json')['exposed_pads'], 'stops': stops}
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('stage 0', 'STOP ' + ', '.join(stops) if stops else 'no STOP', 'netlist', netlist['equal'], 'allowance', allowance['equal'], 'M3', m3_ok)
    sys.exit(1 if stops else 0)


if __name__ == '__main__':
    main(*sys.argv[1:4])
