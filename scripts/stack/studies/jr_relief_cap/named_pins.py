"""JR relaxed-guard relief study, DS-338 step 3: the hand trial's failed QFN pad 15/16 and SOIC pins, sited or unsited per run.

Usage: named_pins.py RESULTS.md OUT.json   (repository root; host python)
Pins: every part pin named in a From or To cell of a RESULTS.md per-edge row whose Result is FAILED, kept when its part's
footprint (fpid in the base proof's fp.json) is a QFN (fpid with QFN, or TI_RRP0016A, the 16-pad QFN the trial calls
"QFN") and the pad is 15 or 16, or is a SOIC (fpid with SOIC, or TSSOP: the trial calls U8314, a TSSOP-14, "SOIC"; any pad). Per run with a
class 6 record (base trial, R0, R1, R3): the pin's class 6 entry (sited, skipped, or not in the class 6 pin list). A run
with no class 6 record is NOT RUN, with the reason from its stop note. Unvalidated draft tooling.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
G = ROOT / '.circuit-cache/jr-relief-cap'
RUNS = {'base': G / 'base/trial', 'R0': G / 'trial/R0/jr-L2', 'C': G / 'trial/C/jr-L2'}  # DS-339 A4: run C beside the base and R0


def main(results_p, out_p):
    fp = {f['ref']: f['fpid'] for f in json.loads((G / 'base/proof/fp.json').read_text())['footprints']}
    named = {}
    for ln in Path(results_p).read_text().splitlines():
        c = [x.strip() for x in ln.split('|')]
        if len(c) < 11 or c[7] != 'FAILED':
            continue
        for cell in (c[3], c[4]):
            m = re.match(r'([A-Z]+\d+)\.(\w+)', cell)
            if not m:
                continue
            ref, pad = m.groups()
            pkg = fp.get(ref, '')
            up = pkg.upper()
            kind = ('QFN' if ('QFN' in up or 'RRP0016A' in up) and pad in ('15', '16') else
                    'SOIC' if 'SOIC' in up or 'TSSOP' in up else None)
            if kind:
                named.setdefault(f'{ref}.{pad}', {'package': pkg, 'kind': kind, 'edges': []})['edges'].append(c[2])
    pins = sorted(named, key=lambda p: (re.sub(r'\d+', lambda m: m.group().zfill(6), p)))
    per_run = {}
    for run, t in RUNS.items():
        r6 = t / 'route/stage2/rec-6-fanout.json'
        if not r6.exists():
            note = G / 'run' / run / 'stopped-ds338.txt'
            per_run[run] = {'status': 'NOT RUN', 'reason': note.read_text().strip() if note.exists() else 'no class 6 record'}
            continue
        rec = {p['pin']: p for p in json.loads(r6.read_text())['pins']}
        st = {}
        for p in pins:
            e = rec.get(p)
            st[p] = ('not in the class 6 pin list' if e is None else f"skipped: {e['skipped']}" if 'skipped' in e and e['skipped']
                     else 'sited' if e.get('sited') else 'unsited')
        per_run[run] = {'status': 'COMPLETE', 'sited': sum(v == 'sited' for v in st.values()), 'unsited': sum(v == 'unsited' for v in st.values()),
                        'pins': st}
    out = {'status': 'UNVALIDATED DRAFT', 'rule': __doc__.split('\n\n', 1)[1].split('Unvalidated')[0].strip(), 'results_md': str(results_p),
           'named_pins': {p: named[p] for p in pins}, 'per_run': per_run}
    Path(out_p).write_text(json.dumps(out, indent=1) + '\n')
    print(len(pins), {r: (v['status'], v.get('sited'), v.get('unsited')) for r, v in per_run.items()})


if __name__ == '__main__':
    main(*sys.argv[1:3])
