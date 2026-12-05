"""Compact record of a variant run (DS-285 stage 2) for the study folder: verifier, counts, allocation, site-alignment
test, verifier mutations, board ERC against design/reports/board-erc.json (new warnings after the interface relabel
listed in full), and the GH disposition. Usage: summarize.py RUN_DIR OUT_DIR"""
import json
import re
import sys
from pathlib import Path


def main(run, out):
    run, out = Path(run), Path(out)
    r = json.loads((run / 'result.json').read_text())
    canon = json.loads((run / 'board-net-tokens.json').read_text())
    name = lambda t: re.sub(r'X[0-9A-F]{20}', lambda m: canon.get(m.group(), m.group()), t)  # noqa: E731
    pin = json.loads((run / 'pin-order-test.json').read_text())
    erc = [{'board_id': e['board_id'], 'errors': e['errors'], 'warnings': e['warnings'],
            'baseline_warnings': e['baseline_warnings'], 'warning_types': e['warning_types'],
            'baseline_warning_types': e['baseline_warning_types'],
            'new_warnings_raw': len(e['new_warnings']), 'gone_warnings_raw': len(e['gone_warnings']),
            'new_after_interface_relabel': [{**w, 'description': name(w['description']), 'items': [name(i) for i in w['items']]}
                                            for w in e['new_after_interface_relabel']],
            'gone_after_interface_relabel': len(e['gone_after_interface_relabel'])} for e in r.get('erc', [])]
    rec = {k: r.get(k) for k in ('decision', 'status', 'stop', 'fixed_inputs_sha256', 'placeholders_in_joint_view_only',
                                 'verifier', 'counts')}
    rec['allocation'] = r.get('allocation')
    rec['site_alignment_test'] = {k: pin[k] for k in ('test', 'status', 'links', 'agree', 'failures')}
    mut = json.loads((run / 'verifier-mutation-test.json').read_text())
    rec['verifier_mutation_test'] = {k: mut[k] for k in ('test', 'expected_pass_throughs', 'declared_pass_throughs',
                                                         'cases', 'good', 'failures')}
    rec['erc'] = erc
    (out / 'result-ds285.json').write_text(json.dumps(rec, indent=1) + '\n')
    (out / 'gh-disposition.json').write_text((run / 'gh-disposition.json').read_text())
    (out / 'pin-order-test.json').write_text((run / 'pin-order-test.json').read_text())
    (out / 'verifier-mutation-test.json').write_text((run / 'verifier-mutation-test.json').read_text())


if __name__ == '__main__':
    main(*sys.argv[1:3])
