"""EL joint parts task, DS-301 (1) check: reads run_cut.sh outputs, writes result-ds301-cut.json; exit 1 on a failed row.

Rows: items_not_allowed 0 on the cut EL copy; every other DRC count, the parity and the unconnected count equal to the
stage 4 EL report; the board file equal to the stage 4 copy loaded and saved by the oracle with no change (resave
control), less UUIDs, except the two keep-out zones; 0 footprints
moved; each cut zone a rectangle ending at x = 314.5 mm (board frame) = 214.5 mm (panel frame), areas before and
after; the tracked EL board unchanged; the J60101 figures against the cut reserves (DS-301: the B.Cu courtyard against
an F.Cu reserve is not a conflict). Usage: check_cut.py OUT_DIR RESULT.json"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_s4 import blocks, kind, repro_check, uuids  # noqa: E402

OFF = (100.0, 50.0)


def load(p):
    return json.loads(Path(p).read_text())


def main(out, result):
    out = Path(out)
    cut = load(out / 'cut.json')
    d, s4 = load(out / 'drc-EL.json'), load(ROOT / '.circuit-cache/el-joint/s4/drc-EL.json')
    cd, cs = Counter(x['type'] for x in d['violations']), Counter(x['type'] for x in s4['violations'])
    counts = {t: [cs[t], cd[t]] for t in sorted(set(cd) | set(cs))}
    others_equal = all(a == b for t, (a, b) in counts.items() if t != 'items_not_allowed')
    a = blocks(out / 'resave.kicad_pcb')
    b = blocks(ROOT / '.circuit-cache/eljcut-osc-stage-optical/osc-stage-optical.kicad_pcb')
    removed, added = a - b, b - a
    changed = sorted({kind(x) for x in removed} | {kind(x) for x in added})
    zone_names = sorted({re.search(r'\(name "([^"]+)"', x)[1] for x in list(removed) + list(added) if re.search(r'\(name "([^"]+)"', x)})
    after = load(out / 'after-osc-stage-optical.json')
    cy = after['joint_courtyards']['J60101']
    holes = {k: v for k, v in after['joint_pads']['J60101'].items() if v[3]}
    pads = {k: v for k, v in after['joint_pads']['J60101'].items() if not v[3]}
    rows = []
    for z in cut['zones']:
        xs = [p[0] for p in z['outline_after']]
        ys = [p[1] for p in z['outline_after']]
        r = [min(xs), min(ys), max(xs), max(ys)]
        rows.append({**{k: z[k] for k in ('name', 'layers', 'area_before_mm2', 'area_after_mm2')},
                     'rect_before_board': [min(p[0] for p in z['outline_before']), min(p[1] for p in z['outline_before']),
                                           max(p[0] for p in z['outline_before']), max(p[1] for p in z['outline_before'])],
                     'rect_after_board': r, 'rect_after_panel': [r[0] - OFF[0], r[1] - OFF[1], r[2] - OFF[0], r[3] - OFF[1]],
                     'J60101_courtyard_into_reserve_x_mm': round(r[2] - cy[1], 4), 'J60101_courtyard_layer': cy[0],
                     'J60101_npth_clear_of_reserve_mm': round(min(v[0] - 0.43 for v in holes.values()) - r[2], 4),
                     'J60101_pad_clear_of_reserve_x_mm': round(min(v[0] for v in pads.values()) - 0.445 - r[2], 4)})
    params = load(ROOT / 'design/stack/geometry/parameters.json')['reserve_overrides']['EL']
    fixed_ok = (out / 'fixed-inputs.sha256').read_text() == (out / 'fixed-inputs-after.sha256').read_text()
    rp = repro_check(out)
    acceptance = {
        'items_not_allowed_0': cd['items_not_allowed'] == 0,
        'other_drc_counts_parity_unconnected_equal_to_stage4': others_equal and len(d['schematic_parity']) == len(s4['schematic_parity']) == 0
        and len(d['unconnected_items']) == len(s4['unconnected_items']),
        'only_the_two_keepout_zones_changed': changed == ['zone'] and len(zone_names) == 2 and len(removed) == len(added) == 2,
        'no_footprint_moved': not cut['footprints_moved'],
        'cut_at_ds31_edge': all(abs(r['rect_after_board'][2] - 314.5) < 1e-9 and abs(r['rect_after_panel'][2] - 214.5) < 1e-9 for r in rows),
        'tracked_EL_board_and_inputs_unchanged': fixed_ok,
        'uuids_unique': uuids(ROOT / '.circuit-cache/eljcut-osc-stage-optical/osc-stage-optical.kicad_pcb')['repeated_values'] == 0,
        'reproducibility_DS287': rp['ok'],
    }
    res = {'test': 'EL joint parts, DS-301 (1): EL reserve keep-outs cut to the DS-31 edge on a copy',
           'status': 'PASS' if all(acceptance.values()) else 'FAIL', 'acceptance': acceptance,
           'frame': 'board frame = panel frame + (100, 50) mm: DS-31 panel x <= 214.5 reads board x <= 314.5; DS-31 '
                    f'reserve_overrides.EL (panel) {params}',
           'zones': rows, 'drc_counts_stage4_vs_cut': counts, 'reproducibility': rp, 'zones_changed': zone_names,
           'note': 'the cut in the tracked EL source is an adoption item (DS-301); unvalidated draft; #318 HOLD'}
    Path(result).write_text(json.dumps(res, indent=1) + '\n')
    print(res['status'], json.dumps(acceptance))
    return 0 if res['status'] == 'PASS' else 1


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:3]))
