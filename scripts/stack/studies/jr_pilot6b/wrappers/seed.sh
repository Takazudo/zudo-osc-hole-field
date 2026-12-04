#!/usr/bin/env bash
# JR pilot 6b: seed .circuit-cache/jr-pilot6b-start/ (never written after this) from pilot 6's durable copy, each file
# checked against that copy's SHA256SUMS first: the board after class 9, dump-9.json (gunzipped; its board_sha256 must
# equal the board's), padshapes.json, the class 1 to 9 proposals and records, the stage 1 board and the 8L copy before
# routing. The project files (as pilot 6) come from this worktree's pilot 6 preparation folder. Then the start folder's
# hash list, kept outside it in .circuit-cache/jr-pilot6b-logs/start.sha256. Usage: seed.sh
set -euo pipefail
cd /home/user/wt-a
SRC=/mnt/project-files/osc-fh12-variant/jr-pilot6/; T=.circuit-cache/jr-pilot6b-start; P=.circuit-cache/jr-pilot6-prep; L=.circuit-cache/jr-pilot6b-logs
[[ -e $T ]] && { echo "refusing: $T exists (seeded once, never written)" >&2; exit 2; }
F=(8l/stage2/board-after-9.kicad_pcb 8l/stage2/dump-9.json.gz 8l/stage2/padshapes.json 8l/stage2/prop-{1-escapes,2-m1,3-m2,4-m3,5-local,6-fanout,7-link,8-dist,9-rest}.json
   8l/stage2/rec-{1-escapes,2-m1,3-m2,4-m3,5-local,6-fanout,7-link,8-dist,9-rest}.json prep/board-stage1.kicad_pcb 8l-copy/osc-jack-right.kicad_pcb)
(cd $SRC && for f in "${F[@]}"; do grep -F "  $f" SHA256SUMS | grep -E "  $f\$"; done > $OLDPWD/$L/seed-inputs.sha256; [[ $(wc -l < $OLDPWD/$L/seed-inputs.sha256) == ${#F[@]} ]] && sha256sum -c $OLDPWD/$L/seed-inputs.sha256) \
  || { echo "STOP: pilot 6 durable inputs do not match its hash list" >&2; exit 1; }

mkdir -p $T/stage2 $T/stage1 $T/8l-copy
for f in "${F[@]}"; do
  case $f in
    8l/stage2/dump-9.json.gz) gunzip -c $SRC$f > $T/stage2/dump-9.json ;;
    8l/stage2/*) cp -p $SRC$f $T/stage2/ ;;
    prep/*) cp -p $SRC$f $T/stage1/ ;;
    8l-copy/*) cp -p $SRC$f $T/8l-copy/ ;;
  esac
done
python3 -c "
import hashlib,json,sys
d=json.load(open('$T/stage2/dump-9.json')); h=hashlib.sha256(open('$T/stage2/board-after-9.kicad_pcb','rb').read()).hexdigest()
sys.exit(0 if d['board_sha256']==h else 1)" || { echo "STOP: dump-9 is not of the board after class 9" >&2; exit 1; }
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P/$f $T/; done
cp -a $P/sheets $T/
(cd $T && find . -type f -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum) > $L/start.sha256
wc -l $L/start.sha256
