#!/usr/bin/env bash
# JR pilot 2 branch A (brief Revision 2, DS-307): Freerouting with the fanout pass off, on fresh copies of the common
# base (stage 2b board). PREP is the preparation folder (its stage2b/board-common.kicad_pcb and records).
#   dsn  PREP DIR                    prepare a fresh copy (route_kicad.py prepare through the oracle, as route.py does) and
#                                    check its DSN keep-outs against prep.json before the attempt
#   run  PREP N T PASSES DIR         route.sh --no-fanout --max-passes PASSES with N threads, T s, 4096 MB heap, under the
#                                    machine heavy-run guard (route.sh's own, HEAVY_GUARD_MAX_RUN = T + 3600); records exit
#                                    code, flags, N, T, nproc, wall time, queue wait, hashes, and the routing-pass lines
#   post PREP SES DIR                replay from a kept session on a fresh copy: prepare + route_kicad.py finish (as
#                                    route.py imports), the critical copper check of every stage 2 and 2b item, native DRC
#                                    and the complete native ratsnest. finish_routes.py is not run.
# Repository root; unvalidated draft tooling.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_pilot2
PREP=$2
[[ $PREP == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $PREP" >&2; exit 2; }
S2=$PREP/stage2b/board-common.kicad_pcb
fresh() {
  local dir=$1
  [[ $dir == .circuit-cache/jr-pilot2-* ]] || { echo "refusing $dir" >&2; exit 2; }
  rm -rf "$dir"; mkdir -p "$dir"
  for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$PREP/$f" "$dir/"; done
  cp -a "$PREP/sheets" "$dir/"
  cp -p "$S2" "$dir/osc-jack-right.kicad_pcb"
  cmp "$S2" "$dir/osc-jack-right.kicad_pcb" || exit 2
}
case $1 in
  dsn)
    DIR=$3; fresh "$DIR"; mkdir -p "$DIR/routing-work"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" --dsn "$DIR/routing-work/input.dsn" || exit 2
    python3 $D/s3_dsncheck.py "$DIR/routing-work/input.dsn" $D/prep.json "$DIR/dsn-check.json"
    ;;
  run)
    N=$3; T=$4; PASSES=$5; DIR=$6; fresh "$DIR"
    sha=$(sha256sum "$DIR/osc-jack-right.kicad_pcb" | cut -d' ' -f1)
    t0=$(date +%s)
    # route.sh already runs under the machine heavy-run guard (scripts/pcbgen/with_route_guard.sh); its run cap is
    # raised above T so the guard never cuts the router short.
    HEAVY_GUARD_MAX_RUN=$((T + 3600)) bash scripts/pcbgen/route.sh osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" \
      --threads "$N" --timeout-sec "$T" --heap-mb 4096 --no-fanout --max-passes "$PASSES" --report "$DIR/routing.json" > "$DIR/route.out" 2>&1
    code=$?
    t1=$(date +%s)
    W=$DIR/routing-work
    h() { [[ -f $1 ]] && sha256sum "$1" | cut -d' ' -f1 || echo absent; }
    python3 - "$DIR" "$N" "$T" "$code" "$((t1 - t0))" "$(nproc)" "$sha" "$(h $W/input.dsn)" "$(h $W/output.ses)" "$(h $W/freerouting.log)" "$PASSES" <<'PY'
import json, sys
from pathlib import Path
d, n, t, code, wall, nproc, sha, dsn, ses, log, passes_flag = sys.argv[1:]
rep = Path(d) / 'routing.json'
r = json.loads(rep.read_text()) if rep.exists() else {}
keep = {k: r.get(k) for k in ('status', 'thread_limit', 'heap_mb', 'time_limit_sec', 'router_runtime_sec', 'sampled_peak_memory_mb',
                              'routed_net_count', 'unrouted_net_count', 'via_count', 'total_track_length_mm', 'router_exit_code',
                              'preexisting_tracks_preserved', 'error', 'router_skipped', 'fanout_enabled', 'max_passes', 'runtime_sec')}
for k in ('before', 'prepared', 'after'):
    if isinstance(r.get(k), dict):
        keep[k] = {x: r[k].get(x) for x in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues')}
logp = Path(d) / 'routing-work/freerouting.log'
import re
# A routing-pass line is a pass line of the router log that does not contain "Fanout" (brief Revision 2).
lines = [l for l in logp.read_text(errors='replace').splitlines() if re.search(r'[Pp]ass (?:no\. ?|#)?\d+', l)] if logp.exists() else []
routing = [l for l in lines if 'Fanout' not in l and 'fanout' not in l]
out = {'dir': d, 'flags': ['--no-fanout', '--max-passes', passes_flag], 'threads': int(n), 'time_limit_sec': int(t), 'heap_mb': 4096, 'nproc': int(nproc),
       'exit_code': int(code), 'wall_sec': int(wall), 'queue_wait_sec': None, 'board_in_sha256': sha, 'dsn_sha256': dsn, 'ses_sha256': ses,
       'session': ses != 'absent', 'log_sha256': log, 'routing_pass_lines': routing, 'routing_pass_count': len(routing),
       'fanout_lines_excluded': [l for l in lines if l not in routing], 'route_py': keep}
w = Path(d) / 'route.out'
if w.exists():
    txt = w.read_text(errors='replace')
    m = re.findall(r'heavy-guard: verdict=\S+ exit=\S+ secs=(\d+)', txt)
    out['guard_run_sec'] = int(m[-1]) if m else None
    out['queued'] = 'heavy-guard: queued behind' in txt or 'waiting for memory' in txt
    out['queue_wait_sec'] = (int(wall) - int(m[-1])) if m else None
    out['queue_wait_basis'] = 'wall time minus the guard run time (heavy-guard verdict line)' if m else 'no guard verdict line'
out['wall_minus_router_sec'] = round(int(wall) - (keep.get('router_runtime_sec') or 0), 3)
(Path(d) / 'attempt.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps(out))
PY
    exit $code
    ;;
  post)
    SES=$3; DIR=$4; fresh "$DIR"; W=$DIR/routing-work; mkdir -p "$W"
    PCB=$DIR/osc-jack-right.kicad_pcb; PY=${PY:-/home/user/venv312/bin/python}; CRIT=$PREP/stage2b/critical-common.json
    cp -p "$SES" "$W/output.ses"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$PCB" --dsn "$W/input.dsn" || exit 2
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py finish osc-jack-right --board "$PCB" --ses "$W/output.ses" --stats "$DIR/import-stats.json" || exit 2
    bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$DIR/dump-import.json" >/dev/null || exit 2
    $PY $D/s2_critical.py check "$DIR/dump-import.json" "$CRIT" "$DIR/critical-import.json"; c1=$?
    bash $D/s2_drc.sh "$DIR" "$DIR/final" | tail -3
    bash scripts/kicad/run.sh python3 scripts/pcbgen/ratsnest.py "$PCB" "$DIR/final/ratsnest.json" >/dev/null || exit 2
    (cd "$DIR" && sha256sum osc-jack-right.kicad_pcb osc-jack-right.kicad_dru osc-jack-right.kicad_pro critical-import.json import-stats.json > files.sha256)
    echo "critical import $c1"
    ;;
esac
