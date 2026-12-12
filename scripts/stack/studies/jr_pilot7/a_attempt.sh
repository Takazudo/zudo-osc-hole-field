#!/usr/bin/env bash
# JR pilot 7 branch A (DS-331): Freerouting as a finisher on fresh copies of the common start (copied from JR pilot 2's
# s3_attempt.sh; paths by argument). COMMON is .circuit-cache/jr-pilot7-common (stage2/board-common.kicad_pcb and the
# project files).
#   dsn  COMMON DIR                  prepare a fresh copy (route_kicad.py prepare through the oracle, as route.py does) and
#                                    check its DSN against the board's rule areas (a_keepouts.py, a_dsncheck.py) before
#                                    any attempt
#   run  COMMON N T PASSES DIR       route.sh --no-fanout --max-passes PASSES with N threads, T s, 4096 MB heap, under the
#                                    machine heavy-run guard (route.sh's own, HEAVY_GUARD_MAX_RUN = T + 3600); records exit
#                                    code, flags, N, T, nproc, wall time, queue wait, hashes, and the routing-pass lines;
#                                    then the kept-copper check of the imported board
#   post COMMON SES DIR              replay from a kept session on a fresh copy: prepare + route_kicad.py finish (as
#                                    route.py imports) and the kept-copper check. finish_routes.py is not run.
# Kept copper: every item of the classes 1 to 6 and 8 proposals present and unchanged (s2_keep.py) on a dump of the
# imported board; free copper (classes 7 and 9 not lifted, the swap pass) is compared too and recorded.
# Repository root; unvalidated draft tooling.
set -uo pipefail
cd "$(dirname "$0")/../../../.."
D=scripts/stack/studies/jr_pilot7; PY=${PY:-/home/user/venv312/bin/python}
COMMON=$2
[[ $COMMON == .circuit-cache/jr-pilot7-common ]] || { echo "refusing $COMMON" >&2; exit 2; }
S2=$COMMON/stage2/board-common.kicad_pcb
fresh() {
  local dir=$1
  [[ $dir == .circuit-cache/jr-pilot7-a* ]] || { echo "refusing $dir" >&2; exit 2; }
  rm -rf "./$dir"; mkdir -p "$dir"
  for f in fp-lib-table sym-lib-table osc-jack-right.kicad_dru osc-jack-right.kicad_pro osc-jack-right.kicad_sch; do cp -p "$COMMON/$f" "$dir/"; done
  cp -a "$COMMON/sheets" "$dir/"
  cp -p "$S2" "$dir/osc-jack-right.kicad_pcb"
  cmp "$S2" "$dir/osc-jack-right.kicad_pcb" || exit 2
}
keepcheck() {   # $1 dir
  local dir=$1 PCB=$1/osc-jack-right.kicad_pcb
  bash scripts/kicad/run.sh python3 scripts/pcbgen/grid_dump.py "$PCB" "$dir/dump-import.json" 2>&1 | grep -v Debug | tail -1
  $PY $D/s2_keep.py "$dir/dump-import.json" "$dir/keep-kept.json" $COMMON/stage2/prop-[1-6]-*.json $COMMON/stage2/prop-8-*.json; k=$?
  $PY $D/s2_keep.py "$dir/dump-import.json" "$dir/keep-free.json" $COMMON/stage2/prop-79-not-lifted.json $COMMON/stage2/prop-s-swap.json; f=$?
  echo "kept copper unchanged rc $k; free copper unchanged rc $f"
  return $k
}
case $1 in
  dsn)
    DIR=$3; fresh "$DIR"; mkdir -p "$DIR/routing-work"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" --dsn "$DIR/routing-work/input.dsn" 2>&1 | grep -v Debug | tail -2 || exit 2
    python3 $D/a_keepouts.py "$S2" "$DIR/expected-keepouts.json"
    python3 $D/a_dsncheck.py "$DIR/routing-work/input.dsn" "$DIR/expected-keepouts.json" "$DIR/dsn-check.json" "$S2"
    if [[ ${FILTER:-0} == 1 ]]; then
      python3 $D/a_dsnfilter.py "$DIR/routing-work/input.dsn" "$DIR/osc-jack-right.kicad_pcb" "$DIR/routing-work/input-unfiltered.dsn" "$DIR/routing-work/dsn-filter.json" || exit 1
      python3 $D/a_dsncheck.py "$DIR/routing-work/input.dsn" "$DIR/expected-keepouts.json" "$DIR/dsn-check-filtered.json" "$S2"
    fi
    ;;
  run)
    N=$3; T=$4; PASSES=$5; DIR=$6; fresh "$DIR"
    sha=$(sha256sum "$DIR/osc-jack-right.kicad_pcb" | cut -d' ' -f1)
    t0=$(date +%s)
    # route.sh already runs under the machine heavy-run guard (scripts/pcbgen/with_route_guard.sh); its run cap is
    # raised above T so the guard never cuts the router short.
    # DS-333: route.py unchanged, run through a_route.py (the neck-down DSN filter inserted after prepare), under
    # the same guard wrapper route.sh uses.
    HEAVY_GUARD_MAX_RUN=$((T + 3600)) bash scripts/pcbgen/with_route_guard.sh python3 $D/a_route.py osc-jack-right --board "$DIR/osc-jack-right.kicad_pcb" \
      --threads "$N" --timeout-sec "$T" --heap-mb 4096 --no-fanout --max-passes "$PASSES" --report "$DIR/routing.json" > "$DIR/route.out" 2>&1
    code=$?
    t1=$(date +%s)
    W=$DIR/routing-work
    h() { [[ -f $1 ]] && sha256sum "$1" | cut -d' ' -f1 || echo absent; }
    python3 - "$DIR" "$N" "$T" "$code" "$((t1 - t0))" "$(nproc)" "$sha" "$(h $W/input.dsn)" "$(h $W/output.ses)" "$(h $W/freerouting.log)" "$PASSES" <<'PY'
import json, re, sys
from pathlib import Path
d, n, t, code, wall, nproc, sha, dsn, ses, log, passes_flag = sys.argv[1:]
rep = Path(d) / 'routing.json'
r = json.loads(rep.read_text()) if rep.exists() else {}
keep = {k: r.get(k) for k in ('status', 'thread_limit', 'heap_mb', 'time_limit_sec', 'router_runtime_sec', 'sampled_peak_memory_mb',
                              'routed_net_count', 'unrouted_net_count', 'via_count', 'total_track_length_mm', 'router_exit_code',
                              'preexisting_tracks_preserved', 'error', 'router_skipped', 'fanout_enabled', 'max_passes', 'runtime_sec',
                              'native_unconnected_edge_count', 'native_gate_status')}
for k in ('before', 'prepared', 'after'):
    if isinstance(r.get(k), dict):
        keep[k] = {x: r[k].get(x) for x in ('rule_errors', 'rule_warnings', 'unconnected_items', 'schematic_parity_issues')}
logp = Path(d) / 'routing-work/freerouting.log'
txt = logp.read_text(errors='replace') if logp.exists() else ''
lines = [l for l in txt.splitlines() if re.search(r'[Pp]ass (?:no\. ?|#)?\d+', l)]
routing = [l for l in lines if 'Fanout' not in l and 'fanout' not in l]
blocked = [l for l in txt.splitlines() if re.search(r'UnknownHost|Connection refused|unreachable|Network is|api\.freerouting|http[s]?://', l)]
out = {'dir': d, 'flags': ['--no-fanout', '--max-passes', passes_flag], 'threads': int(n), 'time_limit_sec': int(t), 'heap_mb': 4096, 'nproc': int(nproc),
       'exit_code': int(code), 'wall_sec': int(wall), 'queue_wait_sec': None, 'board_in_sha256': sha, 'dsn_sha256': dsn, 'ses_sha256': ses,
       'session': ses != 'absent', 'log_sha256': log, 'routing_pass_lines': routing, 'routing_pass_count': len(routing),
       'fanout_lines_excluded': [l for l in lines if l not in routing], 'outside_requests_blocked': blocked, 'route_py': keep}
w = Path(d) / 'route.out'
if w.exists():
    txt2 = w.read_text(errors='replace')
    m = re.findall(r'heavy-guard: verdict=\S+ exit=\S+ secs=(\d+)', txt2)
    out['guard_run_sec'] = int(m[-1]) if m else None
    out['queued'] = 'queued behind' in txt2 or 'waiting for memory' in txt2
    out['queue_wait_sec'] = (int(wall) - int(m[-1])) if m else None
    out['queue_wait_basis'] = 'wall time minus the guard run time (heavy-guard verdict line)' if m else 'no guard verdict line'
out['wall_minus_router_sec'] = round(int(wall) - (keep.get('router_runtime_sec') or 0), 3)
(Path(d) / 'attempt.json').write_text(json.dumps(out, indent=1) + '\n')
print(json.dumps({k: v for k, v in out.items() if k not in ('routing_pass_lines', 'fanout_lines_excluded')}))
PY
    python3 $D/a_keepouts.py "$S2" "$DIR/expected-keepouts.json" >/dev/null
    [[ -f $W/input.dsn ]] && python3 $D/a_dsncheck.py "$W/input.dsn" "$DIR/expected-keepouts.json" "$DIR/dsn-check-filtered.json" "$S2"
    [[ -f $W/input-unfiltered.dsn ]] && python3 $D/a_dsncheck.py "$W/input-unfiltered.dsn" "$DIR/expected-keepouts.json" "$DIR/dsn-check-unfiltered.json" "$S2"
    if [[ -f $W/freerouting.log ]]; then
      grep -n -i -E 'clearance|violation|conflict|overlap|not legal|illegal|cannot|could not|fixed' "$W/freerouting.log" > "$DIR/router-clearance-lines.txt" || true
      echo "router log lines matching clearance terms: $(wc -l < "$DIR/router-clearance-lines.txt")"
    fi
    if [[ -f $W/output.ses ]]; then
      keepcheck "$DIR"; kc=$?
      $PY $D/a_neckcopper.py "$DIR/dump-import.json" $COMMON/stage3/dump.json "$DIR/osc-jack-right.kicad_pcb" "$DIR/osc-jack-right.kicad_pro" "$DIR/neck-copper.json"
      echo "keepcheck rc $kc"
    fi
    exit $code
    ;;
  post)
    SES=$3; DIR=$4; fresh "$DIR"; W=$DIR/routing-work; mkdir -p "$W"
    PCB=$DIR/osc-jack-right.kicad_pcb
    cp -p "$SES" "$W/output.ses"
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py prepare osc-jack-right --board "$PCB" --dsn "$W/input.dsn" 2>&1 | grep -v Debug | tail -1 || exit 2
    bash scripts/kicad/run.sh python3 scripts/pcbgen/route_kicad.py finish osc-jack-right --board "$PCB" --ses "$W/output.ses" --stats "$DIR/import-stats.json" 2>&1 | grep -v Debug | tail -2; fin=${PIPESTATUS[0]}
    echo "finish rc $fin"
    keepcheck "$DIR"
    ;;
esac
