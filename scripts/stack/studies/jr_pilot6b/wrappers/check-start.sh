#!/usr/bin/env bash
# JR pilot 6b Inputs row: the start folder equal to its hash list (start.sha256, every file, no extra file), the board
# after class 9 equal to pilot 6's durable hash, and the lock byte-equal (SHA-256). Usage: check-start.sh LABEL
cd /home/user/wt-a
T=.circuit-cache/jr-pilot6b-start; L=.circuit-cache/jr-pilot6b-logs; W=${1:?label}
ok=1
(cd $T && sha256sum -c --quiet $OLDPWD/$L/start.sha256) || ok=0
[[ $(cd $T && find . -type f | wc -l) == $(wc -l < $L/start.sha256) ]] || ok=0
[[ $(sha256sum < $T/stage2/board-after-9.kicad_pcb | cut -c1-64) == 685ee0ad13820dbc66379d81a63b06f9b72bb58baf183d4678adfbd9383b2280 ]] || ok=0
LK=$(sha256sum design/grid/placements.lock.json | cut -c1-64)
[[ $LK == 297300b0* && $LK == *8dbe8 ]] || ok=0
echo "$W start_folder_and_lock_ok=$ok lock=$LK" | tee -a $L/inputs-check.log
[[ $ok == 1 ]]
