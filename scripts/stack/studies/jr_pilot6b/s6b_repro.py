"""JR pilot 6b reproducibility row: compare a second swap run with the record run. Host python.

Usage: s6b_repro.py RECORD_STAGE2 SECOND_STAGE2 MAX_EDGES|none OUT.json
With MAX_EDGES (50) the second run covered the first 50 queued edges: its proposal must equal byte for byte the record
run's proposal written at queue entry 50 (prop-s-swap-at-50.json), and its per-edge and swap records must equal the
record run's first 50 pass 1 entries. Otherwise the proposals, the boards after the swap and the records without
process_sec must be byte-identical. Unvalidated draft tooling.
"""
import hashlib
import json
import sys
from pathlib import Path


def h(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(a, b, m, out):
    a, b = Path(a), Path(b)
    ra, rb = json.loads((a / 'rec-s-swap.json').read_text()), json.loads((b / 'rec-s-swap.json').read_text())
    if m not in ('none', ''):
        n = int(m)
        ea = [e for e in ra['edges'] if e['pass'] == 1][:n]
        sa = [s for s in ra['swaps'] if s['pass'] == 1 and s['edge']['index'] in {e['index'] for e in ea}]
        res = {'scope': f'the first {n} queued edges (the record run took more than 3,600 s of process time)',
               'proposal_sha256_record_at_entry_50': h(a / 'prop-s-swap-at-50.json'), 'proposal_sha256_second': h(b / 'prop-s-swap.json'),
               'proposal_byte_identical': (a / 'prop-s-swap-at-50.json').read_bytes() == (b / 'prop-s-swap.json').read_bytes(),
               'edge_records_equal': ea == rb['edges'], 'swap_records_equal': sa == rb['swaps'],
               'second_run_trials': rb['trials'], 'second_run_process_sec': rb['process_sec']}
        res['identical'] = res['proposal_byte_identical'] and res['edge_records_equal'] and res['swap_records_equal']
    else:
        strip = lambda r: {k: v for k, v in r.items() if k != 'process_sec'}
        res = {'scope': 'the whole pass', 'proposal_byte_identical': (a / 'prop-s-swap.json').read_bytes() == (b / 'prop-s-swap.json').read_bytes(),
               'board_byte_identical': (a / 'board-after-swap.kicad_pcb').read_bytes() == (b / 'board-after-swap.kicad_pcb').read_bytes(),
               'record_equal_without_process_sec': strip(ra) == strip(rb)}
        res['identical'] = all(res[k] for k in ('proposal_byte_identical', 'board_byte_identical', 'record_equal_without_process_sec'))
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print(json.dumps(res))
    sys.exit(0 if res['identical'] else 1)


if __name__ == '__main__':
    main(*sys.argv[1:5])
