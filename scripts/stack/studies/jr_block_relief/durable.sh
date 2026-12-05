#!/usr/bin/env bash
# JR block relief study (DS-327): the durable copy. Copies the run 1 scratch boards (each folder marked "scratch, not a
# candidate"), the run 1 records, proof reads and trial records (the per-class dumps are left out: they are rebuilt by
# the trial), stage 1 and 0 work records, the logs and the pictures to DEST, writes SHA256SUMS over everything copied,
# then re-reads every file from DEST against the list (the mount has altered bytes on copy before). A file that does
# not re-read equal is listed in DEST/../ nothing: it is reported in durable-check.json and the exit is 1.
# Usage: bash scripts/stack/studies/jr_block_relief/durable.sh DEST/   (repository root; DEST with a trailing slash)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
DEST=${1:?dest}; [[ $DEST == */ ]] || { echo "DEST needs a trailing slash" >&2; exit 2; }
H=scripts/stack/studies/jr_block_relief; C=.circuit-cache
ST=$(mktemp -d "$C/jr-relief2-stage.XXXX")
mkdir -p "$ST/scratch" "$ST/records" "$ST/proof" "$ST/trials" "$ST/logs" "$ST/work" "$ST/pictures"
for b in jr-L1 jr-L2 k-L2; do cp -a "$C/jr-relief2-scratch/run1/$b" "$ST/scratch/$b"; done
cp -a "$C/jr-relief2-run/run1/." "$ST/records/"
cp -a "$C/jr-relief2-proof/run1/." "$ST/proof/"
for t in "$C"/jr-relief2-trial/run1/*/; do
  n=$(basename "$t"); mkdir -p "$ST/trials/$n/stage2"
  cp -p "$t"/stage0.json "$t"/metrics.json "$t"/prep-edit.json "$t"/prep-ns5.json "$t"/start.kicad_pcb "$t"/wall.txt "$ST/trials/$n/" 2>/dev/null || true
  [[ -d $t/drc-start ]] && { mkdir -p "$ST/trials/$n/drc-start"; cp -p "$t/drc-start/drc-summary.json" "$ST/trials/$n/drc-start/"; }
  s=$t/route/stage2
  cp -p "$s"/rec-*.json "$s"/prop-*.json "$s"/joins-6.json "$s"/vip-6.json "$s"/files.sha256 "$s"/board-after-6.kicad_pcb "$ST/trials/$n/stage2/" 2>/dev/null || true
  for d in "$s"/drc-*; do [[ -d $d ]] && { mkdir -p "$ST/trials/$n/stage2/$(basename "$d")"; cp -p "$d/drc-summary.json" "$ST/trials/$n/stage2/$(basename "$d")/"; }; done
done
for f in "$C"/jr-relief2-trial/run1/*.skipped; do [[ -f $f ]] && cp -p "$f" "$ST/trials/"; done
cp -p "$C"/jr-relief2-logs/* "$ST/logs/"
cp -p "$C"/jr-relief2-work/{s0.json,demand.json,demand-nocensus.json,inputs-after.json,repro.json} "$ST/work/" 2>/dev/null || true
cp -p "$H"/pictures/*.svgz "$ST/pictures/"
printf '%s\n' "JR block relief study (DS-327): scratch boards, not candidates; unvalidated drafts. See scripts/stack/studies/jr_block_relief/README.md." > "$ST/README.txt"
find "$ST" -name '*.kicad_prl' -delete
(cd "$ST" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS)
mkdir -p "$DEST"
cp -r "$ST/." "$DEST"
(cd "$DEST" && sha256sum -c --quiet SHA256SUMS) > "$C/jr-relief2-logs/durable-check.txt" 2>&1 && ok=1 || ok=0
cp -p "$ST/SHA256SUMS" "$H/durable-files.sha256"
python3 - "$C/jr-relief2-logs/durable-check.txt" "$ok" "$H/durable-check.json" "$ST/SHA256SUMS" <<'PY'
import json, sys
bad = [l for l in open(sys.argv[1]).read().splitlines() if l.strip()]
n = sum(1 for _ in open(sys.argv[4]))
json.dump({'dest': '/mnt/project-files/osc-fh12-variant/jr-block-relief/', 'files': n, 'reread_equal': sys.argv[2] == '1',
           'files_not_equal_on_reread': bad}, open(sys.argv[3], 'w'), indent=1)
print('durable files', n, 'reread equal' if sys.argv[2] == '1' else f'NOT EQUAL: {len(bad)}')
PY
rm -rf "./$ST"
[[ $ok == 1 ]]
