"""JR pilot 2 stage 1 record: prep.json from the stage 1 outputs (brief Revision 2, DS-307). Host python.
Usage: s1_record.py BASE_DIR PREP_DIR REPLAY_DIR START_COMMIT OUT.json"""
import hashlib
import json
import re
import sys
from pathlib import Path


def jl(p):
    return json.loads(Path(p).read_text())


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main(base, prep, rep, start, out):
    prep, rep = Path(prep), Path(rep)
    e = jl(prep / 'stage1/edit.json')
    nd = jl(prep / 'stage1/neckdown-removed.json')
    drc = jl(prep / 'stage1/drc-summary.json')
    rats = jl(prep / 'stage1/ratsnest.json')
    src = Path(base)
    exp = e.pop('expected_rule_areas')
    fos = [z for z in exp if 'future-output-protection' in z['name']]
    rest = [z for z in exp if 'future-output-protection' not in z['name'] and not z['name'].startswith('jr-pilot:no-signal')]
    raw = (prep / 'stage1/drc.json').read_text()
    res = {
        'schema_version': 1, 'brief': 'circuit/orchestration/campaigns/osc-stack-20261114/mc04-jr-pilot2-routing-brief-20261201.md Revision 2 (DS-307)',
        'status': 'stage 1 preparation copy of an unvalidated draft; limits ASSUMED; nothing adopted; #318 stays HOLD',
        'start_commit': start, 'copy': str(prep), 'source': str(src),
        'step1_clean_base': e['step1_clean_base'],
        'step2_keepout_trim': e['step2_keepout_trim'],
        'step3_neckdown_removed': nd,
        'step4_rules': {'kicad_dru_byte_equal_to_rule_copy': sha(prep / 'osc-jack-right.kicad_dru') == sha(src / 'osc-jack-right.kicad_dru'),
                        'kicad_dru_sha256': sha(prep / 'osc-jack-right.kicad_dru'),
                        'kicad_pro_byte_equal_to_rule_copy': sha(prep / 'osc-jack-right.kicad_pro') == sha(src / 'osc-jack-right.kicad_pro'),
                        'note': 'the two neck-down rules match nothing once the areas are gone; rule 1 and rule 2 apply'},
        'step5_no_signal_areas': e['step5_no_signal_areas'],
        'step6_mounting_pads': 'not touched; the base already has the 14 FH12 mounting pads on AGND',
        'rule_copy_equality': 'the base .kicad_dru and .kicad_pro equal the rule copy (fh12s3r-boards.sha256), checked in stage 0',
        'expected_keepouts': {
            'rule': 'the DSN of each attempt may carry only these rule areas as keep-outs: the two no-signal areas (wire_keepout '
                    'on In1.Cu/In4.Cu), the 43 output-protection areas plus the replacement, and the board\'s own definition keep-outs',
            'no_signal': [z for z in exp if z['name'].startswith('jr-pilot:no-signal')],
            'output_protection': {'count': len(fos), 'areas': fos},
            'board_definition_other': {'count': len(rest), 'areas': rest},
            'total_rule_areas': len(exp), 'any_rule_area_forbidding_nothing': [z['name'] for z in exp if not any(z['disallow'].values())]},
        'drc_end_of_stage1': {'command': 'kicad-cli pcb drc --schematic-parity --refill-zones --format json --severity-all (scripts/kicad/run.sh)',
                              **drc, 'report_sha256': sha(prep / 'stage1/drc.json'),
                              'report_sha256_without_date': hashlib.sha256(re.sub(r'^\s*"date": "[^"]*",\n', '', raw, count=1, flags=re.M).encode()).hexdigest(),
                              'pass': drc['schematic_parity_issues'] == 0 and drc['rule_errors'] == 0},
        'native_ratsnest': {k: rats[k] for k in ('native_unconnected_edges', 'native_open_net_count')},
        'native_ratsnest_note': 'board as saved, zones unfilled',
        'board_sha256': sha(prep / 'osc-jack-right.kicad_pcb'),
        'reproducibility': {'second_run': str(rep), 'board_byte_identical': sha(prep / 'stage1/board-stage1.kicad_pcb') == sha(rep / 'osc-jack-right.kicad_pcb'),
                            'drc_summary_identical': (prep / 'stage1/drc-summary.json').read_bytes() == (rep / 'stage1/drc-summary.json').read_bytes()},
    }
    Path(out).write_text(json.dumps(res, indent=1) + '\n')
    print('prep.json', res['drc_end_of_stage1']['pass'], res['reproducibility'], res['expected_keepouts']['total_rule_areas'])


if __name__ == '__main__':
    main(*sys.argv[1:6])
