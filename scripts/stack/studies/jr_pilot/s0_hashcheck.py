"""JR pilot stage 0: check the pinned inputs (brief Revision 2, Base and Acceptance row Inputs). Host python.
Usage (repository root): s0_hashcheck.py OUT.json"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

LOCK_SHA = '297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check(listfile, cwd):
    r = subprocess.run(['sha256sum', '-c', str(Path(listfile).resolve())], cwd=cwd, capture_output=True, text=True)
    lines = r.stdout.splitlines()
    return {'list': listfile, 'list_sha256': sha(listfile), 'entries': len(lines), 'ok': sum(l.endswith(': OK') for l in lines), 'exit': r.returncode}


def main(out):
    net = '.circuit-cache/fh12-variant/run/netlists/osc-jack-right.net'
    alloc = 'scripts/stack/studies/link_net_alloc/link-net-allocation-candidate.json'
    res = {
        'stage3_copies': check('/mnt/project-files/osc-fh12-variant/stage3/boards.sha256', '.circuit-cache'),
        'rule_copies_local': check('.circuit-cache/fh12s3r-boards.sha256', '.circuit-cache'),
        'rule_copies_list_equals_durable': sha('.circuit-cache/fh12s3r-boards.sha256') == sha('/mnt/project-files/osc-fh12-variant/stage3-rules/fh12s3r-boards.sha256'),
        'jr_board_stage3': sha('.circuit-cache/fh12s3-osc-jack-right/osc-jack-right.kicad_pcb'),
        'jr_board_rule_copy': sha('.circuit-cache/fh12s3r-osc-jack-right/osc-jack-right.kicad_pcb'),
        'netlist': {'path': net, 'sha256': sha(net)},
        'allocation': {'path': alloc, 'sha256': sha(alloc)},
        'lock': {'path': 'design/grid/placements.lock.json', 'sha256': sha('design/grid/placements.lock.json')},
        'definition': {'path': 'design/boards/osc-jack-right.json', 'sha256': sha('design/boards/osc-jack-right.json')},
        'neckdown_source': {'path': 'design/partition/neckdown-areas.json', 'sha256': sha('design/partition/neckdown-areas.json')},
        'seeding': 'wt-a .circuit-cache already held the stage 3 and rule copies; no reseed from the durable mount was needed',
    }
    s3, rc = res['stage3_copies'], res['rule_copies_local']
    res['pins_match'] = (s3['ok'] == s3['entries'] == 175 and rc['ok'] == rc['entries'] == 178 and res['rule_copies_list_equals_durable']
                         and res['jr_board_stage3'] == res['jr_board_rule_copy'] and res['jr_board_stage3'].startswith('482024a5')
                         and res['netlist']['sha256'].startswith('045508fa') and res['allocation']['sha256'].startswith('8c1bee03')
                         and res['lock']['sha256'] == LOCK_SHA and rc['list_sha256'].startswith('bba71fee') and s3['list_sha256'].startswith('21db265f'))
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('pins_match', res['pins_match'])
    return 0 if res['pins_match'] else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1]))
