#!/usr/bin/env bash
# Same input board, old sync (HEAD) and new sync (working tree); outputs must be byte-identical.
set -u
cd /home/user/wt-c
for b in osc-jack-right osc-core; do
  cp boards/$b/$b.kicad_pcb .circuit-cache/s5a/$b.old.kicad_pcb
  cp boards/$b/$b.kicad_pcb .circuit-cache/s5a/$b.new.kicad_pcb
  bash scripts/kicad/run.sh python3 .circuit-cache/s5a/sync_base.py $b --output .circuit-cache/s5a/$b.old.kicad_pcb > .circuit-cache/s5a/$b.old.log 2>&1; ro=$?
  bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py $b --output .circuit-cache/s5a/$b.new.kicad_pcb > .circuit-cache/s5a/$b.new.log 2>&1; rn=$?
  if cmp -s .circuit-cache/s5a/$b.old.kicad_pcb .circuit-cache/s5a/$b.new.kicad_pcb; then same=IDENTICAL; else same=DIFFERENT; fi
  echo "$b old_rc=$ro new_rc=$rn old-vs-new $same old_sha=$(sha256sum .circuit-cache/s5a/$b.old.kicad_pcb|cut -c1-16) new_sha=$(sha256sum .circuit-cache/s5a/$b.new.kicad_pcb|cut -c1-16)"
done
