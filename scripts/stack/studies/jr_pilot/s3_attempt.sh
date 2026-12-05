#!/usr/bin/env bash
# JR pilot stage 3 (brief Revision 3, DS-299).
#   dsn  DIR          prepare a fresh copy of the stage 2 board in DIR (route_kicad.py prepare through the oracle, as
#                     route.py does) and check its DSN keep-outs against prep.json before any attempt
#   run  N T DIR      router attempt on a fresh copy in DIR: route.sh with N threads, T s, 4096 MB heap, under the
#                     machine heavy-run guard (route.sh's own); records exit code, N, T, nproc, wall time and hashes of DSN, SES and log
#   post SES DIR      from a kept session file on a fresh copy in DIR: prepare + finish (SES import, as route.py does),
#                     critical copper check, finish_routes.py --max-rips 0 and the check again (finishing dropped if
#                     it fails), the 14 mounting pads to AGND with the final refill (s3_mp.py), native DRC and the
#                     complete native ratsnest; then hashes of the board and every record. SES 'none': no session
#                     file exists, so steps 6 and 7 run on the prepared stage 2 board and import/finishing are not run
# The stage 2 board is .circuit-cache/jr-pilot-prep/stage2/board-stage2.kicad_pcb. Repository root; unvalidated draft.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_pilot
PREP=.circuit-cache/jr-pilot-prep
S2=$PREP/stage2/board-stage2.kicad_pcb
fresh() {
  local dir=$1
  [[ $dir == .circuit-cache/jr-pilot-* ]] || { echo "refusing $dir" >&2; exit 2; }
  rm -rf "$dir"; mkdir -p "$dir"
  for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$dir/"; done
  cp -a "$PREP/sheets" "$dir/"
  cp -p "$S2" "$dir/osc-jack-right.kicad_pcb"
  cmp "$S2" "$dir/osc-jack-right.kicad_pcb" || exit 2
}
case $1 in
  dsn)
    DIR=$2; fresh "$DIR"; mkdir -p "$DIR/routing-work"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" --dsn "$DIR/routing-work/input.dsn" || exit 2
    python3 $D/s3_dsncheck.py "$DIR/routing-work/input.dsn" $D/prep.json "$DIR/dsn-check.json"
    ;;
  run)
    N=$2; T=$3; DIR=$4; fresh "$DIR"
    sha=$(sha256sum "$DIR/osc-jack-right.kicad_pcb" | cut -d' ' -f1)
    t0=$(date +%s)
    # route.sh already runs under the machine heavy-run guard (scripts/pcbgen/with_route_guard.sh); its run cap is
    # raised above T so the guard never cuts the router short.
    HEAVY_GUARD_MAX_RUN=$((T + 3600)) bash scripts/pcbgen/route.sh osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" \
      --threads "$N" --timeout-sec "$T" --heap-mb 4096 --report "$DIR/routing.json" > "$DIR/route.out" 2>&1
    code=$?
    t1=$(date +%s)
    W=$DIR/routing-work
    h() { [[ -f $1 ]] && sha256sum "$1" | cut -d' ' -f1 || echo absent; }
    python3 - "$DIR" "$N" "$T" "$code" "$((t1 - t0))" "$(nproc)" "$sha" "$(h $W/input.dsn)" "$(h $W/output.ses)" "$(h $W/freerouting.log)" <<'PY'
import json, sys
from pathlib import Path
d, n, t, code, wall, nproc, sha, dsn, ses, log = sys.argv[1:]
rep = Path(d) / 'routing.json'
r = json.loads(rep.read_text()) if rep.exists() else {}
keep = {k: r.get(k) for k in ('status', 'thread_limit', 'heap_mb', 'time_limit_sec', 'router_runtime_sec', 'sampled_peak_memory_mb',
                              'routed_net_count', 'unrouted_net_count', 'via_count', 'total_track_length_mm', 'router_exit_code',
                              'preexisting_tracks_preserved', 'error', 'router_skipped')}
for k in ('before', 'prepared', 'after'):
    if isinstance(r.get(k), dict):
        keep[k] = {x: r[k].get(x) for x in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues')}
logp = Path(d) / 'routing-work/freerouting.log'
passes = None
if logp.exists():
    import re
    txt = logp.read_text(errors='replace')
    nums = [int(x) for x in re.findall(r'[Pp]ass (?:no\. ?|#)?(\d+)', txt)]
    passes = max(nums) if nums else None
out = {'dir': d, 'threads': int(n), 'time_limit_sec': int(t), 'heap_mb': 4096, 'nproc': int(nproc), 'exit_code': int(code), 'wall_sec': int(wall),
       'board_in_sha256': sha, 'dsn_sha256': dsn, 'ses_sha256': ses, 'log_sha256': log, 'passes_seen_in_log': passes, 'route_py': keep}
(Path(d) / 'attempt.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps(out))
PY
    exit $code
    ;;
  post)
    SES=$2; DIR=$3; fresh "$DIR"; W=$DIR/routing-work; mkdir -p "$W"
    PCB=$DIR/osc-jack-right.kicad_pcb; PY=${PY:-/home/user/venv312/bin/python}; CRIT=$PREP/stage2/critical.json
    if [[ $SES == none ]]; then
      # No attempt produced a session file: steps 6 and 7 on the stage 2 board itself (zones as route.py prepares them).
      bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$PCB" --dsn "$W/input.dsn" || exit 2
      bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$DIR/dump-import.json" >/dev/null || exit 2
      $PY $D/s2_critical.py check "$DIR/dump-import.json" "$CRIT" "$DIR/critical-import.json"
      echo "not run: no session file" > "$DIR/finishing.txt"; cp -p "$PCB" "$DIR/board-before-mp.kicad_pcb"
      bash scripts/kicad/run.sh python3 $D/s3_mp.py "$PCB" "$DIR/mp.json" || exit 2
      bash $D/s2_drc.sh "$DIR" "$DIR/final" | tail -3
      bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$DIR/final/ratsnest.json" >/dev/null || exit 2
      (cd "$DIR" && sha256sum osc-jack-right.kicad_pcb osc-jack-right.kicad_dru osc-jack-right.kicad_pro mp.json critical-import.json finishing.txt > files.sha256)
      exit 0
    fi
    cp -p "$SES" "$W/output.ses"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$PCB" --dsn "$W/input.dsn" || exit 2
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py finish osc-jack-right --board "$PCB" --ses "$W/output.ses" --stats "$DIR/import-stats.json" || exit 2
    bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$DIR/dump-import.json" >/dev/null || exit 2
    $PY $D/s2_critical.py check "$DIR/dump-import.json" "$CRIT" "$DIR/critical-import.json"; c1=$?
    cp -p "$PCB" "$DIR/board-imported.kicad_pcb"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/finish_routes.py osc-jack-right --board "$PCB" --max-rips 0 --report "$DIR/finish-report.json"
    echo "finish exit $?"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$DIR/dump-finish.json" >/dev/null || exit 2
    $PY $D/s2_critical.py check "$DIR/dump-finish.json" "$CRIT" "$DIR/critical-finish.json"; c2=$?
    if [[ $c2 != 0 ]]; then
      cp -p "$PCB" "$DIR/board-finished-dropped.kicad_pcb"; cp -p "$DIR/board-imported.kicad_pcb" "$PCB"; echo dropped > "$DIR/finishing.txt"
    else
      echo kept > "$DIR/finishing.txt"
    fi
    cp -p "$PCB" "$DIR/board-before-mp.kicad_pcb"
    bash scripts/kicad/run.sh python3 $D/s3_mp.py "$PCB" "$DIR/mp.json" || exit 2
    bash $D/s2_drc.sh "$DIR" "$DIR/final" | tail -3
    bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$DIR/final/ratsnest.json" >/dev/null || exit 2
    (cd "$DIR" && sha256sum osc-jack-right.kicad_pcb osc-jack-right.kicad_dru osc-jack-right.kicad_pro board-imported.kicad_pcb mp.json \
       critical-import.json critical-finish.json finish-report.json import-stats.json finishing.txt > files.sha256)
    echo "critical import $c1 finish $c2 finishing $(cat "$DIR/finishing.txt")"
    ;;
esac
