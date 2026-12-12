#!/usr/bin/env bash
# DS-377 (3): sync idempotence on EL and one O board, KiCad 10.0.6 through scripts/kicad/run.sh.
# From both starting points (the tracked synced board, and the pre-sync board at PRE_SYNC, default bb199faa) the
# sync command must end on a fixed point: a second run is byte-identical, and no track, arc, via or zone is lost.
set -euo pipefail
repo_root=$(cd "${BASH_SOURCE[0]%/*}/../.." && pwd -P)
cd "$repo_root"
PRE_SYNC=${PRE_SYNC:-bb199faa}
scratch=.circuit-cache/pcbgen-idempotence
rm -rf "$scratch"; mkdir -p "$scratch"
# segments, arcs, vias and zones not named pcbgen:<board>: (sync owns and may rewrite those keep-outs)
count() { python3 -c "
import re,sys
t=open(sys.argv[1]).read();b=sys.argv[2]
z=re.findall(r'^\t\(zone\n(?:\t\t.*\n)*?\t\t\(name \"([^\"]*)\"',t,re.M)
nz=len(re.findall(r'^\t\(zone\b',t,re.M))
print(len(re.findall(r'^\t\(segment\b',t,re.M)),len(re.findall(r'^\t\(arc\b',t,re.M)),len(re.findall(r'^\t\(via\b',t,re.M)),
      nz-sum(1 for n in z if n.startswith('pcbgen:'+b+':')))" "$1" "$2"; }
fail=0
for b in osc-stage-optical osc-octave-1; do
  for start in tracked "$PRE_SYNC"; do
    f="$scratch/$b-$start.kicad_pcb"
    if [ "$start" = tracked ]; then cp "boards/$b/$b.kicad_pcb" "$f"; else git show "$start:boards/$b/$b.kicad_pcb" > "$f"; fi
    before=$(count "$f" "$b")
    bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "$f" > /dev/null 2>&1
    cp "$f" "$f.first"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "$f" > /dev/null 2>&1
    after=$(count "$f" "$b")
    same=$(cmp -s "$f" "$f.first" && echo IDENTICAL || echo DIFFERENT)
    echo "$b from $start: second run $same; segments arcs vias zones $before -> $after"
    [ "$same" = IDENTICAL ] && [ "$before" = "$after" ] || fail=1
  done
done
[ "$fail" = 0 ] || { echo 'sync idempotence: FAIL' >&2; exit 1; }
echo 'sync idempotence: PASS (EL and O1, tracked and pre-sync starts; unvalidated drafts)'
