#!/usr/bin/env bash
# JR pilot 7 stage 0 step 1: seed .circuit-cache/jr-pilot7-start/ (never written after this). The starting board is JR pilot
# 6b's final board from its durable copy (swap/stage2/board-after-swap.kicad_pcb), with that copy's swap proposal and record,
# each checked against the durable SHA256SUMS line. Pilot 6b's durable copy holds no project or rule files; they, the
# class 1 to 9 proposals and records, padshapes.json, the stage 1 board and the 8L copy come from this worktree's pilot 6b
# start folder, each checked against pilot 6b's durable start hash list (logs/start.sha256). Then the start folder's hash
# list, kept outside it in .circuit-cache/jr-pilot7-logs/start.sha256. Usage: seed.sh
set -euo pipefail
cd /home/user/wt-a
SRC=/mnt/project-files/osc-fh12-variant/jr-pilot6b/; P6B=.circuit-cache/jr-pilot6b-start; T=.circuit-cache/jr-pilot7-start; L=.circuit-cache/jr-pilot7-logs
[[ -e $T ]] && { echo "refusing: $T exists (seeded once, never written)" >&2; exit 2; }
mkdir -p $L
F=(swap/stage2/board-after-swap.kicad_pcb swap/stage2/prop-s-swap.json swap/stage2/rec-s-swap.json)
(cd $SRC && for f in "${F[@]}"; do grep -E "  $f\$" SHA256SUMS; done) > $L/seed-durable.sha256
[[ $(wc -l < $L/seed-durable.sha256) == ${#F[@]} ]] || { echo "STOP: durable lines missing" >&2; exit 1; }
cp -p ${SRC}logs/start.sha256 $L/p6b-start.sha256
(cd $SRC && sha256sum -c --quiet $OLDPWD/$L/seed-durable.sha256) || { echo "STOP: pilot 6b durable files differ from SHA256SUMS" >&2; exit 1; }
(cd $P6B && sha256sum -c --quiet $OLDPWD/$L/p6b-start.sha256) || { echo "STOP: pilot 6b start folder differs from its durable hash list" >&2; exit 1; }
mkdir -p $T/stage1 $T/stage2 $T/8l-copy
cp -p ${SRC}swap/stage2/board-after-swap.kicad_pcb $T/osc-jack-right.kicad_pcb
cp -p ${SRC}swap/stage2/prop-s-swap.json ${SRC}swap/stage2/rec-s-swap.json $T/stage2/
for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p $P6B/$f $T/; done
cp -a $P6B/sheets $T/
cp -p $P6B/stage1/board-stage1.kicad_pcb $T/stage1/
cp -p $P6B/8l-copy/osc-jack-right.kicad_pcb $T/8l-copy/
cp -p $P6B/stage2/padshapes.json $P6B/stage2/prop-*.json $P6B/stage2/rec-*.json $T/stage2/
# the copies re-read against the lists (the mount has altered bytes on copy before)
(cd $T && sed 's#swap/stage2/board-after-swap.kicad_pcb#osc-jack-right.kicad_pcb#; s#swap/stage2/#stage2/#' $OLDPWD/$L/seed-durable.sha256 | sha256sum -c --quiet) || { echo "STOP: seeded durable copies differ" >&2; exit 1; }
(cd $T && grep -v -E "  (stage2/board-after-9.kicad_pcb|stage2/dump-9.json)\$" $OLDPWD/$L/p6b-start.sha256 | sha256sum -c --quiet) || { echo "STOP: seeded start files differ" >&2; exit 1; }
(cd $T && find . -type f -printf '%P\n' | LC_ALL=C sort | xargs -d '\n' sha256sum) > $L/start.sha256
wc -l $L/start.sha256
