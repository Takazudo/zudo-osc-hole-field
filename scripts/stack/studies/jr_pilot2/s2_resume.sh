#!/usr/bin/env bash
# JR pilot 2 resume check (brief Revision 3, DS-309, section Resume): the base and K copies, rule copy, allocation and
# lock against their pins (s0_seed.py check), the netlist exported again through the oracle against stage0.json, and
# the stage 1 board against prep.json. Writes resume.json. Exit 1 on any difference (a STOP).
# Usage: bash scripts/stack/studies/jr_pilot2/s2_resume.sh START_COMMIT   (repository root). Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
START=${1:?start commit}
D=scripts/stack/studies/jr_pilot2; B=.circuit-cache/jr-pilot2-base; W=.circuit-cache/jr-pilot2-s0/resume
# the netlist names its source path, so the copy sits where stage 0 exported it (.circuit-cache/jr-pilot2-s0/base/)
C=.circuit-cache/jr-pilot2-s0/base
rm -rf "$W" "$C"; mkdir -p "$W" "$C"; cp -a "$B/." "$C/"
python3 $D/s0_seed.py check "$W/inputs.json" > /dev/null
bash scripts/kicad/run.sh kicad-cli sch export netlist --output "$W/osc-jack-right.net" "$C/osc-jack-right.kicad_sch" > /dev/null
python3 - "$START" "$W" <<'PY'
import hashlib, json, re, sys
from pathlib import Path
start, w = sys.argv[1], Path(sys.argv[2])
sha = lambda b: hashlib.sha256(b).hexdigest()
d = Path('scripts/stack/studies/jr_pilot2')
st0, prep = json.loads((d / 'stage0.json').read_text()), json.loads((d / 'prep.json').read_text())
inp = json.loads((w / 'inputs.json').read_text())
net = (w / 'osc-jack-right.net').read_bytes()
nodate = re.sub(rb'\n\s*\(date "[^"]*"\)', b'', net, count=1)
want = st0['item1_base']['netlist']
s1 = Path('.circuit-cache/jr-pilot2-prep/stage1/board-stage1.kicad_pcb')
res = {'brief': 'mc04-jr-pilot2-routing-brief-20261201.md Revision 3 (DS-309), section Resume', 'start_commit': start,
       'inputs': inp,
       'inputs_equal': all(c['equal'] for c in inp['copies'].values()) and inp['rule_copy']['kicad_dru_equal'] and inp['rule_copy']['kicad_pro_equal']
                       and all(p['equal'] for p in inp['pins'].values()),
       'netlist': {'sha256_raw': sha(net), 'sha256_without_date_line': sha(nodate),
                   'equal_without_date_line': sha(nodate) == want['sha256_without_date_line'], 'raw_equal': sha(net) == want['sha256_raw']},
       'stage1_board': {'path': str(s1), 'sha256': sha(s1.read_bytes()), 'prep_json': prep['board_sha256']},
       'stage0_json_stands': True, 'prep_json_stands': True}
res['stage1_board']['equal'] = res['stage1_board']['sha256'] == prep['board_sha256']
res['pass'] = res['inputs_equal'] and res['netlist']['equal_without_date_line'] and res['stage1_board']['equal']
(d / 'resume.json').write_text(json.dumps(res, indent=1) + '\n')
print(json.dumps({'inputs_equal': res['inputs_equal'], 'netlist': res['netlist'], 'stage1_equal': res['stage1_board']['equal'], 'pass': res['pass']}))
sys.exit(0 if res['pass'] else 1)
PY
