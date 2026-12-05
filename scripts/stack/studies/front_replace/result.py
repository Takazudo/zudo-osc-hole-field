"""Collect one run of the study into the result record kept with the study (result-ds271.json): input hashes, height
class counts, the step 0 screen with its alternatives and verdict, the first area plan per board, today's metric
baselines and the hashes of every run file. Host python. Usage: result.py RUN_DIR OUT.json"""
import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402


def main(run, out):
    run = Path(run)
    res = {'brief': C.BRIEF, 'revision': 3, 'status': 'unvalidated draft study; stops before placer round 1',
           'inputs': C.jload(run / 'inputs.json')['files'], 'boards': {}}
    for b in C.BOARDS:
        h = C.jload(run / b / 'heights.json')
        s = C.jload(run / b / 'screen.json')
        row = {'height_classes': h['counts'], 'identity_unbound': h['identity_unbound'],
               'adoption_gate_parts_on_the_front_today': h['adoption_gate_parts_on_the_front_today'],
               'screen': {k: s[k] for k in ('movable_smd_parts', 'courtyard_mm2', 'need_mm2', 'balanced_lower_bound_fill',
                                            'cases', 'verdict', 'stop', 'passes_only_with_release')}}
        if (run / b / 'plan.json').exists():
            p = C.jload(run / b / 'plan.json')
            row['area_plan'] = {'face_today': p['face_today'], 'unplanned': p['unplanned'],
                                'rectangles': [{k: r.get(k) for k in ('function', 'face', 'parts', 'need_mm2', 'start_xy', 'rect',
                                                                      'centre_offset_from_start_mm', 'channel_mm', 'narrowed_channel')
                                                if k in r} for r in p['rectangles']]}
        m = C.jload(run / b / 'metrics.json')
        row['baseline'] = {'M1': {k: m['M1'][k] for k in ('pairs', 'met', 'missed')},
                           'M2': {k: m['M2'][k] for k in ('pads', 'met', 'fraction')},
                           'M3': {k: v for k, v in m['M3'].items() if k != 'parts'}, 'ratsnest': m['ratsnest']}
        res['boards'][b] = row
    res['run_files'] = [{'path': str(p.relative_to(run)), 'sha256': hashlib.sha256(p.read_bytes()).hexdigest()}
                        for p in sorted(run.rglob('*')) if p.is_file() and p.name != 'run.log']
    C.write(out, res)


if __name__ == '__main__':
    main(*sys.argv[1:3])
