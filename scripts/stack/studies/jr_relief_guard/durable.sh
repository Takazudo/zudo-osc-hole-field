#!/usr/bin/env bash
# JR relaxed-guard relief study (DS-337): the durable copy. Copies each run's records (level record, move lists, cost,
# proof figures, R0 comparison, timing and gate notes), each run's scratch board folder (marked "scratch, not a
# candidate"), proof reads, and trial records (per-class dumps left out: the trial rebuilds them), the work inputs that no
# durable list holds (work/base), the logs and the pictures to DEST; writes durable-files.sha256 over everything copied,
# waits 10 s, then re-reads every file from DEST against the list (the mount has altered bytes on copy before). Exit 1 if
# any file does not re-read equal (listed in durable-check.json).
# Usage: bash scripts/stack/studies/jr_relief_guard/durable.sh DEST/   (repository root; DEST with a trailing slash)
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
DEST=${1:?dest}; [[ $DEST == */ ]] || { echo "DEST needs a trailing slash" >&2; exit 2; }
H=scripts/stack/studies/jr_relief_guard; G=.circuit-cache/jr-relief-guard
ST=$(mktemp -d "$G/stage.XXXX")
mkdir -p "$ST/records" "$ST/scratch" "$ST/proof" "$ST/trials" "$ST/logs" "$ST/work" "$ST/pictures"
for R in "$G"/run/R*/; do
  n=$(basename "$R"); cp -a "$R" "$ST/records/$n"
  [[ -d $G/scratch/$n/jr-L2 ]] && { mkdir -p "$ST/scratch/$n"; cp -a "$G/scratch/$n/jr-L2" "$ST/scratch/$n/"; }
  [[ -d $G/proof/$n/jr-L2 ]] && { mkdir -p "$ST/proof/$n"; cp -a "$G/proof/$n/jr-L2" "$ST/proof/$n/"; }
  t=$G/trial/$n/jr-L2
  if [[ -d $t ]]; then
    o=$ST/trials/$n/jr-L2; mkdir -p "$o/stage2"
    cp -p "$t"/stage0.json "$t"/metrics.json "$t"/prep-edit.json "$t"/prep-ns5.json "$t"/start.kicad_pcb "$t"/wall.txt "$o/" 2>/dev/null || true
    [[ -d $t/drc-start ]] && { mkdir -p "$o/drc-start"; cp -p "$t/drc-start/drc-summary.json" "$o/drc-start/"; }
    s=$t/route/stage2
    cp -p "$s"/rec-*.json "$s"/prop-*.json "$s"/joins-6.json "$s"/vip-6.json "$s"/files.sha256 "$s"/board-after-6.kicad_pcb "$o/stage2/" 2>/dev/null || true
    for d in "$s"/drc-*; do [[ -d $d ]] && { mkdir -p "$o/stage2/$(basename "$d")"; cp -p "$d/drc-summary.json" "$o/stage2/$(basename "$d")/"; }; done
  fi
done
cp -p "$G"/logs/* "$ST/logs/"
cp -a "$G/work/base" "$ST/work/base"; cp -p "$G/work/demand.json" "$ST/work/"
cp -p "$H"/pictures/*.svgz "$ST/pictures/"
printf '%s\n' "JR relaxed-guard relief study (DS-337): scratch boards, not candidates; unvalidated drafts. See scripts/stack/studies/jr_relief_guard/README.md." > "$ST/README.txt"
find "$ST" -name '*.kicad_prl' -delete
(cd "$ST" && find . -type f ! -name durable-files.sha256 -print0 | sort -z | xargs -0 sha256sum > durable-files.sha256)
mkdir -p "$DEST"
cp -r "$ST/." "$DEST"
sleep 10
(cd "$DEST" && sha256sum -c --quiet durable-files.sha256) > "$G/durable-check.txt" 2>&1 && ok=1 || ok=0
cp -p "$ST/durable-files.sha256" "$H/durable-files.sha256"
python3 - "$G/durable-check.txt" "$ok" "$H/durable-check.json" "$ST/durable-files.sha256" "$DEST" <<'PY'
import json, sys
bad = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
n = sum(1 for _ in open(sys.argv[4]))
json.dump({'dest': sys.argv[5], 'files': n, 'reread_equal': sys.argv[2] == '1', 'files_not_equal_on_reread': bad}, open(sys.argv[3], 'w'), indent=1)
print('durable files', n, 'reread equal' if sys.argv[2] == '1' else f'NOT EQUAL: {len(bad)}')
PY
rm -rf "./$ST"
[[ $ok == 1 ]]
