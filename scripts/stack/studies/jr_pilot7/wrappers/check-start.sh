#!/usr/bin/env bash
# JR pilot 7 Inputs row: the start folder equal to its hash list (every file, no extra file), the starting board equal to
# pilot 6b's durable hash, and the lock byte-equal. Usage: check-start.sh LABEL
cd /home/user/wt-a
T=.circuit-cache/jr-pilot7-start; L=.circuit-cache/jr-pilot7-logs; W=${1:?label}
ok=1
(cd $T && sha256sum -c --quiet $OLDPWD/$L/start.sha256) || ok=0
[[ $(cd $T && find . -type f | wc -l) == $(wc -l < $L/start.sha256) ]] || ok=0
[[ $(sha256sum < $T/osc-jack-right.kicad_pcb | cut -c1-64) == 1f45802ba0a67f496d4e8b58ca30c7b87c05f4646a75088ca6b9d6e89df6ad7d ]] || ok=0
LK=$(sha256sum design/grid/placements.lock.json | cut -c1-64)
[[ $LK == 297300b067fd646624b9e501791163fa2d60702862b61568753bf92e5b88dbe8 ]] || ok=0
echo "$(date -u +%FT%TZ) $W start_folder_and_lock_ok=$ok lock=$LK" | tee -a $L/inputs-check.log
[[ $ok == 1 ]]
