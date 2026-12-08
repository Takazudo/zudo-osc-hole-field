#!/usr/bin/env python3
"""FA stage 1b step 6 (DS-367, DS-368): the c6 rebind record for the 13 position rebinds.

Replays the link gate (links_gate.generate) with the position rebinds of link-gate-options.json and records, against
the gate record of the base commit:
- the old and new rectangles of each rebound link, with its cause and ruling, and that the new rectangles equal the
  target boards (the three-way table targets; for the JL links also the DS-248 hand re-site of fh12-site-run2e.json);
- that every other link is byte-equal to the base record (fixed inputs, DS-366);
- the pre-c6 geometry, signal and positions digests (the signal and positions pins must not change);
- the c6 output digest under the new geometry pin, and that c6's eight links keep their positions and riders.

Writes records/c6-rebind.json; --check verifies it. The rebind of the pins in links_gate_c6.py follows this record
(test_c6_rebind.py ties them together).
  python3 scripts/stack/studies/fa_stage1b/c6_rebind.py [--check]
"""
from __future__ import annotations
import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / 'scripts/stack/geometry'))
import links_gate as lg  # noqa: E402
import links_gate_c6 as c6  # noqa: E402

BASE = '2f9a79a9'
OUT = ROOT / 'scripts/stack/studies/fa_stage1b/records/c6-rebind.json'
TABLE = ROOT / 'scripts/stack/studies/fa_stage1b/records/three-way-table.json'
RUN2E = ROOT / 'design/stack/geometry/links/fh12-site-run2e.json'
OLD_PINS = {'geometry': 'c9da0a3ddda1e426737e67974e4f9b8a321602c6efc5bd1258075cecd7581709',
            'signal': '70335b6d45781946dddabeb3fbdb86dcf0924c2dd79355dd4e7f08443f5c584b',
            'positions': 'f1d03b6ab6aadfc2530d6e22b0596598d51a468bdcaff978152f5ec85acd94a6'}
OLD_OUTPUT = '07c2932a96d94941bc9be25b9e9c26dfdc47406075eb2cc6e487fb447cdf6bd6'
RECTS = ('slot', 'front_connector', 'front_tail', 'K_tail', 'K_connector')
ANALYSIS = ('position_rebind',)


def replay():
    """The gate document with c6 applied under the pre-c6 geometry of this replay (signal and positions pins kept)."""
    cap = {}
    real, valid = c6.apply, c6.valid_record
    pins = (c6.SOURCE_GEOMETRY_SHA256, c6.OUTPUT_LINKS_SHA256)

    def apply(doc, inp=None):
        cap['pre'] = copy.deepcopy(doc)
        c6.SOURCE_GEOMETRY_SHA256 = c6.geometry_digest(doc)
        c6.valid_record = lambda d: True
        try:
            return real(doc, inp)
        finally:
            c6.valid_record = valid
    c6.apply = apply
    try:
        doc = lg.generate()
    finally:
        c6.apply = real
        c6.SOURCE_GEOMETRY_SHA256, c6.OUTPUT_LINKS_SHA256 = pins
    return cap['pre'], doc


def riders(link):
    return {k: sorted(((r['net'], r['site'], r.get('host') or r.get('from')), r['distance_mm']) for r in link.get(k, []))
            for k in ('riders_in', 'riders_out')}


def link_digest(link):
    """The digest of one link's share of the c6 geometry pin (the fields links_gate_c6.geometry_digest reads)."""
    return c6.digest({k: v for k, v in link.items() if k not in
                      ('positions', 'signals', 'grounds', 'unused', 'riders_in', 'riders_out', 'c6_circuits_needed')})


def build():
    base = json.loads(subprocess.run(['git', '-C', str(ROOT), 'show', f'{BASE}:design/stack/geometry/links/link-gate.json'],
                                     capture_output=True, check=True, text=True).stdout)
    gopts = json.loads((ROOT / lg.GATE_OPTIONS_FILE).read_text())
    rebinds = {b['link']: b for b in lg.position_rebinds(gopts)}
    pre, doc = replay()
    new = {'geometry': c6.geometry_digest(pre), 'signal': c6.signal_digest(pre),
           'positions': c6.digest([x['positions'] for x in pre['links']])}
    a = {x['id']: x for x in base['links']}
    b = {x['id']: x for x in doc['links']}
    table = {r['link']: r for r in json.loads(TABLE.read_text())['rows']}
    run2e = {x['id']: x for x in json.loads(RUN2E.read_text())['links']}
    rebound = {}
    for lid, rb in rebinds.items():
        old, nw = a[lid]['geometry'], b[lid]['geometry']
        t = table[lid]
        tk, tf = t['target_K'][0], t['target_front'][0]
        target = {'K_connector': tk['courtyard'], 'front_connector': tf['courtyard']}
        if lid.startswith('JL-'):
            target['slot'] = t['slot_record']
        row = {'cause': rb['cause'], 'ruling': rb['ruling'], 'front_board': rb['front_board'],
               'target_refs': {'K': tk['ref'], 'front': tf['ref']},
               'old': {'slot_centre': a[lid]['slot_centre'], 'direction': a[lid]['direction'],
                       'front_extension_mm': old['front_extension_mm'], 'K_extension_mm': old['K_extension_mm'],
                       **{k: old[k] for k in RECTS}},
               'new': {'slot_centre': b[lid]['slot_centre'], 'direction': b[lid]['direction'],
                       'front_extension_mm': nw['front_extension_mm'], 'K_extension_mm': nw['K_extension_mm'],
                       **{k: nw[k] for k in RECTS}},
               'changed_rects': [k for k in RECTS if old[k] != nw[k]],
               'new_equals_target': {k: nw[k] == v for k, v in target.items()},
               'gate_screen_at_new_position': b[lid]['position_rebind']['gate_screen'],
               'cable_needed_mm': [a[lid]['cable_needed_mm'], b[lid]['cable_needed_mm']],
               'displaced': {'old': a[lid]['displaced'], 'new': b[lid]['displaced']}}
        row['link_geometry_digest'] = {'old': link_digest(a[lid]), 'new': link_digest(b[lid])}
        if b[lid]['position_rebind'].get('open_finding'):
            row['open_finding'] = b[lid]['position_rebind']['gate_screen']
        if lid in run2e:
            row['new_equals_run2e_hand_site'] = {k: nw[k] == run2e[lid]['geometry'][k] for k in RECTS}
        rebound[lid] = row
    others = {k: {f: {'old': a[k].get(f), 'new': b[k].get(f)} for f in sorted(set(a[k]) | set(b[k]))
                  if f not in ('riders_in', 'riders_out') and a[k].get(f) != b[k].get(f)}
              for k in sorted(a) if k not in rebinds}
    others = {k: {'fields': v, 'link_geometry_digest': {'old': link_digest(a[k]), 'new': link_digest(b[k])},
                  'cause': 'latch_reach remaining follows the parts the rebound links displace (links_gate._latch reads '
                           'every placed link); no rectangle changes'}
              for k, v in others.items() if v}
    c6_links = {name: {'output_positions_equal_previous': a[name]['positions'] == b[name]['positions'],
                       'riders_equal_previous': riders(a[name]) == riders(b[name])}
                for name in doc['c6']['changed_links']}
    return {
        'record': 'FA stage 1b step 6: c6 rebind for the 13 position rebinds (DS-367, DS-368, DS-369)',
        'pin_rule': 'DS-369: the links_gate_c6.py geometry and output pins are copied from new_source_pins and '
                    'new_output_links_sha256 of this record; test_c6_rebind.py recomputes them from link-gate.json',
        'status': 'unvalidated draft; nothing adopted; #318 HOLD',
        'base': BASE,
        'method': 'links_gate.generate() replayed with link-gate-options.json position_rebinds; the rebound links are '
                  'built at the ruled position after the unchanged search and are not searched; compared with the base '
                  'commit gate record',
        'old_source_pins': OLD_PINS, 'old_output_links_sha256': OLD_OUTPUT,
        'new_source_pins': new, 'new_output_links_sha256': c6.digest(doc['links']),
        'historical_source': {'source_sha256': c6.SOURCE_SHA256, 'source_object_sha256': c6.SOURCE_OBJECT_SHA256},
        'signal_and_positions_unchanged': new['signal'] == OLD_PINS['signal'] and new['positions'] == OLD_PINS['positions'],
        'rebound_links': rebound,
        'other_links_changed': others,
        'other_links_compared': len([k for k in a if k not in rebinds]),
        'c6_links': c6_links,
        'o_k_front_ends_held_at_record': {k: a[k]['geometry']['front_connector'] for k in ('O-K-O1', 'O-K-O3', 'O-K-O5')},
        'o_k_note': 'O1, O3 and O5 have no front-board target in retained-placement-sources.json; their K ends agree with '
                    'the target K and their front ends stay at the gate record (DS-368)',
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    rec = build()
    text = json.dumps(rec, indent=1, ensure_ascii=False) + '\n'
    if args.check:
        if OUT.read_text() != text:
            print('c6-rebind.json is stale', file=sys.stderr)
            return 1
        print('c6-rebind.json current')
        return 0
    OUT.write_text(text)
    print(json.dumps({k: rec[k] for k in ('new_source_pins', 'new_output_links_sha256', 'signal_and_positions_unchanged',
                                         'other_links_changed')}, indent=1))
    return 0


if __name__ == '__main__':
    sys.exit(main())
