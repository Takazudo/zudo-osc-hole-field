#!/usr/bin/env bash
# DS-328 review note 1: the hardened plane-step guard (each saved footprint compared with its source, child order
# ignored, before the write-back). Runs the oracle regression test (which now includes a footprint moved in memory),
# then the hardened step on scratch copies of v8r2 JR, v8r2 JL and v8 K, and compares each output's sha256 with the
# output the unhardened fixed step wrote earlier (.circuit-cache/r2psf-<b>/, .circuit-cache/psf-osc-core/): the guard
# adds a check and no write, so the bytes must be equal. Records in .circuit-cache/v8-records/guard/; guard.json beside
# this script. KiCad through scripts/kicad/run.sh, serial. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
S=scripts/stack/studies/variant_rebuild_8l; R=.circuit-cache/v8-records/guard
F='/^swig\/python/d;/Debug: Adding duplicate image handler/d'
oracle() { bash scripts/kicad/run.sh python3 "$@" 2>&1 | sed -e "$F"; return "${PIPESTATUS[0]}"; }
rm -rf "./$R"; mkdir -p "$R"
rc=0; bash scripts/pcbgen/test_prepare_zones_only.sh > "$R/test.log" 2>&1 || rc=$?; echo "$rc" > "$R/test-exit.txt"; cat "$R/test.log"
for pair in osc-jack-right:v8r2:r2psf osc-jack-left:v8r2:r2psf osc-core:v8:psf; do
  IFS=: read -r b src prev <<< "$pair"
  T=.circuit-cache/guard-$b; rm -rf "./$T"; mkdir -p "$T"
  if oracle scripts/pcbgen/prepare_source_planes.py $b --board .circuit-cache/$src-$b/$b.kicad_pcb --output "$T/$b.kicad_pcb" \
      --receipt "$R/receipt-$b.json" > "$R/prepare-$b.log"; then echo accepted > "$R/status-$b.txt"; else echo refused > "$R/status-$b.txt"; fi
  tail -1 "$R/prepare-$b.log"
  { sha256sum "$T/$b.kicad_pcb" 2>/dev/null || echo "- missing"; sha256sum ".circuit-cache/$prev-$b/$b.kicad_pcb"; } | awk '{print $1}' > "$R/sha-$b.txt"
done
python3 - "$R" "$S/guard.json" <<'PY'
import json, sys
r, out = sys.argv[1:]
res = {'oracle_test': {'exit': int(open(f'{r}/test-exit.txt').read()), 'log': [l for l in open(f'{r}/test.log').read().splitlines() if l.startswith(('PASS', 'Traceback', 'AssertionError', 'ValueError'))]}}
ok = res['oracle_test']['exit'] == 0
for b, src in (('osc-jack-right', 'v8r2'), ('osc-jack-left', 'v8r2'), ('osc-core', 'v8')):
    new, prev = open(f'{r}/sha-{b}.txt').read().split()
    row = {'source': f'.circuit-cache/{src}-{b}', 'prepare': open(f'{r}/status-{b}.txt').read().strip(), 'output_sha256': new,
           'earlier_fixed_step_output_sha256': prev, 'byte_identical': new == prev}
    row['pass'] = row['prepare'] == 'accepted' and row['byte_identical']; ok &= row['pass']; res[b] = row
res['pass'] = ok
open(out, 'w').write(json.dumps(res, indent=1) + '\n'); print(json.dumps(res))
sys.exit(0 if ok else 1)
PY
