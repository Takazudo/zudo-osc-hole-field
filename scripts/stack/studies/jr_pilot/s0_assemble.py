"""JR pilot stage 0: assemble stage0.json from the item 1 to 8 inventory and the probe outputs (brief Revision 2, DS-298).

Host python with shapely (venv312). Usage: s0_assemble.py OUT_DIR START_COMMIT HASHCHECK.json STAGE0.json (run_s0.sh runs every step)
OUT_DIR is .circuit-cache/jr-pilot-s0/out (inventory at its root, probes under 0/, a/ and b/).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

from shapely.geometry import Point, box
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[4]


def jl(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def sha_undated(p):
    text = Path(p).read_text()
    return hashlib.sha256(re.sub(r'^\s*"date": "[^"]*",\n', '', text, count=1, flags=re.M).encode()).hexdigest()


def drc_items(path):
    d = jl(path)
    errs = [{'type': v['type'], 'description': v['description'], 'items': [i['description'] for i in v['items']]}
            for v in d['violations'] if v['severity'] == 'error']
    by = {}
    for v in d['violations']:
        k = f"{v['type']}/{v['severity']}"
        by[k] = by.get(k, 0) + 1
    return {'kicad_version': d['kicad_version'], 'parity_items': d['schematic_parity'], 'parity_count': len(d['schematic_parity']),
            'error_items': errs, 'error_count': len(errs), 'per_type': dict(sorted(by.items())),
            'unconnected_items_listed': len(d['unconnected_items']), 'unconnected_listed_is_capped_floor': len(d['unconnected_items']) >= 499}


def neckdown_dsn_effect(out):
    ex = jl(out / 'a/extract.json')
    rats = jl(out / 'a/ratsnest.json')['native_open_edges_by_net']
    nd = [z for z in ex['zones'] if z['name'].endswith(':neckdown')]
    shapes = []
    for z in nd:
        pts = z['polygon'][0]['outline']
        shapes.append(box(min(p[0] for p in pts), min(p[1] for p in pts), max(p[0] for p in pts), max(p[1] for p in pts)))
    u = unary_union(shapes)
    pads = [(f['ref'], p['num'], p['net']) for f in ex['footprints'] for p in f['pads'] if p['net'] and u.contains(Point(p['xy']))]
    nets = {n for _, _, n in pads}
    open_nets = [n for n in nets if n in rats]
    fh = [(f['ref'], p['num']) for f in ex['footprints'] if 'FH12' in f['fpid'] for p in f['pads'] if u.intersects(box(*p['bbox']))]
    return {'fh12_pads_touching': len(fh), 'fh12_connectors_touching': sorted({r for r, _ in fh}),
            'areas': len(nd), 'layers': sorted({l for z in nd for l in z['layers']}), 'union_area_mm2': round(u.area, 2),
            'pads_with_centre_inside': len(pads), 'footprints_with_a_pad_inside': len({r for r, _, _ in pads}),
            'nets_with_a_pad_inside': len(nets), 'open_nets_with_a_pad_inside': len(open_nets),
            'open_edges_on_those_nets': sum(rats[n] for n in open_nets), 'open_edges_total': sum(rats.values()),
            'critical_note': 'the DSN gives Freerouting each neck-down rule area (nothing disallowed on the board) as a full keepout on F.Cu, '
                             'In2.Cu, In3.Cu and B.Cu; Freerouting behaviour at pads inside a keepout is NOT RUN here'}


def main(out_dir, start, hashcheck, dest):
    out = Path(out_dir)
    inv = jl(out / 'stage0-items1-8.json')
    probes = {}
    for v in ('0', 'a', 'b'):
        d = out / v
        probes[v] = {'edit': jl(d / 'edit.json'), 'project_settings': jl(d / 'project-settings.json'),
                     'prepared_summary': {k: x for k, x in jl(d / 'prepared-summary.json').items() if k != 'unrouted_nets'},
                     'prepared_drc': drc_items(d / 'prepared-drc.json'),
                     'native_ratsnest_after_prepare': {k: jl(d / 'ratsnest.json')[k] for k in ('native_unconnected_edges', 'native_open_net_count')},
                     'dsn': jl(d / 'dsn.json'),
                     'files': {'input.dsn': sha(d / 'input.dsn'), 'prepared-drc.json': sha(d / 'prepared-drc.json'),
                               'prepared-drc.json_without_date': sha_undated(d / 'prepared-drc.json'),
                               'prepared_board': (d / 'after.sha256').read_text().split()[0]}}
        for t in probes[v]['edit'].get('trim', []):
            t.pop('outline_after', None)
    res = {
        'schema_version': 1,
        'brief': inv['brief'],
        'stage': 0,
        'status': 'stage 0 inventory and probes on scratch copies of an unvalidated draft; limits ASSUMED; nothing adopted; #318 stays HOLD; '
                  'stage 1 not started',
        'start_commit': start,
        'regeneration': 'bash scripts/checks/regen-all.sh: exit 0, no tracked change, so no regeneration commit',
        'inputs': jl(hashcheck),
        'scratch': '.circuit-cache/jr-pilot-s0/ (reseeded from .circuit-cache/fh12s3r-osc-jack-right/ before each probe variant)',
        'tools': {'oracle': 'KiCad 10.0.6 through scripts/kicad/run.sh (pinned image)', 'router': 'not run (stage 3 only)',
                  'scripts': ['scripts/stack/studies/jr_pilot/s0_extract.py', 'scripts/stack/studies/mc04_k_replace/extract_k.py',
                              'scripts/pcbgen/ratsnest.py', 'scripts/stack/studies/front_replace/metrics.py',
                              'scripts/stack/studies/jr_pilot/s0_analyze.py', 'scripts/stack/studies/jr_pilot/s0_probe.sh',
                              'scripts/stack/studies/jr_pilot/s0_probe_edit.py', 'scripts/stack/studies/jr_pilot/s0_dsn.py',
                              'scripts/stack/studies/jr_pilot/s0_assemble.py']},
    }
    for k, v in inv.items():
        if k.startswith('item'):
            res[k] = v
    res['item9_plane_probe'] = {
        'variant_a': 'trim + jr-pilot:no-signal:In1.Cu and :In4.Cu (tracks disallowed only), layers left signal',
        'variant_b': 'as a, plus In1.Cu and In4.Cu set to layer type power',
        'dsn_export': 'route.py path: project_settings(), then route_kicad.py prepare (zones, classes, refill, ExportSpecctraDSN)',
        'a_in1_in4_wire_keepouts': probes['a']['dsn']['in1_in4_wire_keepouts'],
        'a_layer_types': probes['a']['dsn']['layers'], 'b_layer_types': probes['b']['dsn']['layers'],
        'a_answer': 'yes: each of In1.Cu and In4.Cu carries one wire_keepout over the full outline [277.5, 70, 414, 214] (board frame)',
        'b_answer': 'the DSN declares In1.Cu and In4.Cu as (type power), keeps the planes AGND/In1 and +12V/In4 and the same two wire_keepouts; '
                    'every other line is identical to variant a. How Freerouting treats a power layer is NOT RUN',
        'baseline_0_in1_in4_keepouts': probes['0']['dsn']['in1_in4_wire_keepouts'],
        'planes_in_dsn': probes['a']['dsn']['planes'],
        'keepout_groups_a': probes['a']['dsn']['by_group'],
        'neckdown_areas_exported_as_full_keepouts': neckdown_dsn_effect(out),
    }
    res['item10_prepared_drc_probe'] = {
        'command': 'route.drc(): kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all, after route_kicad.py prepare',
        'variant_a': probes['a']['prepared_drc'], 'variant_b': probes['b']['prepared_drc'], 'baseline_0': probes['0']['prepared_drc'],
        'router_would_start': {v: probes[v]['prepared_summary']['router_would_start'] for v in probes},
        'native_ratsnest_after_prepare': {v: probes[v]['native_ratsnest_after_prepare'] for v in probes},
        'trim_touch_items': 'none: after the zero-margin trim no items_not_allowed item names J701901, J701701 or J701801',
    }
    res['probes'] = {v: {k: x for k, x in p.items() if k not in ('dsn', 'prepared_drc')} for v, p in probes.items()}
    res['stops'] = []
    res['not_run'] = [
        'Freerouting and every stage 1 to 3 step: stage 0 only; the router is never started',
        'How Freerouting treats a (type power) layer and pads inside a DSN keepout: no router run',
        'neckdown_areas.py and --select: not run; the default-mode redraw and an equivalent IC list are computed read-only',
        'Any electrical, plane, stitching, fabrication or physical check: out of stage 0 scope',
    ]
    Path(dest).write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o)) + '\n')
    print('stage0.json written', Path(dest).stat().st_size, 'bytes')


if __name__ == '__main__':
    main(*sys.argv[1:5])
