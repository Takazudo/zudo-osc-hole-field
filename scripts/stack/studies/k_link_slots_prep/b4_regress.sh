#!/usr/bin/env bash
# K link slot preparation, step B4 (DS-340 addendum 1): every existing board definition regenerates byte-identical.
# For each board definition in design/boards (not the fixtures): a copy of the tracked board (or none, when the tracked
# tree has no board at the default path) is synced by the generator at the start commit 41d80b57 (scripts/pcbgen sync.py,
# definition.py and geometry.py from git, in a scratch package) and by the working tree's generator, each into its own
# scratch file; the two files must be byte-identical. Tracked boards are never written.
# S1 (DS-345) reruns it into .circuit-cache/k-slots-prep/s1-b4 after the corner-fillet form.
# Usage: bash scripts/stack/studies/k_link_slots_prep/b4_regress.sh OUT_DIR   (repository root; oracle through run.sh)
set -euo pipefail
cd "$(dirname "$0")/../../../.."
OUT=${1:?out}; [[ $OUT == .circuit-cache/k-slots-prep/b4 || $OUT == .circuit-cache/k-slots-prep/s1-b4 ]] || { echo "refusing $OUT" >&2; exit 2; }
OLD=$OUT/oldcode; mkdir -p "$OLD/oldpcbgen" "$OUT/old" "$OUT/new"; touch "$OLD/oldpcbgen/__init__.py"
for f in sync definition geometry; do git show 41d80b57:scripts/pcbgen/$f.py > "$OLD/oldpcbgen/$f.py"; done
sed -i "s#^ROOT=Path(__file__).resolve().parents\[2\]#ROOT=Path(__file__).resolve().parents[5]#; s#from scripts.pcbgen.definition import#from oldpcbgen.definition import#; s#from scripts.pcbgen.geometry import#from oldpcbgen.geometry import#; s#^sys.path.insert(0,str(ROOT))#sys.path.insert(0,str(ROOT));sys.path.insert(0,str(Path(__file__).resolve().parents[1]))#" "$OLD/oldpcbgen/sync.py"
: > "$OUT/result.tsv"
for b in osc-control osc-core osc-jack-left osc-jack-right osc-octave-1 osc-octave-2 osc-octave-3 osc-octave-4 osc-octave-5 osc-stage-optical; do
  rm -f "$OUT/old/$b.kicad_pcb" "$OUT/new/$b.kicad_pcb"
  start=none
  if [[ -f boards/$b/$b.kicad_pcb ]]; then cp -p boards/$b/$b.kicad_pcb "$OUT/old/"; cp -p boards/$b/$b.kicad_pcb "$OUT/new/"; start=tracked; fi
  o=0; n=0
  bash scripts/kicad/run.sh python3 "$OLD/oldpcbgen/sync.py" "$b" --output "$OUT/old/$b.kicad_pcb" > "$OUT/old/$b.log" 2>&1 || o=$?
  bash scripts/kicad/run.sh python3 scripts/pcbgen/sync.py "$b" --output "$OUT/new/$b.kicad_pcb" > "$OUT/new/$b.log" 2>&1 || n=$?
  if [[ $o -ne 0 || $n -ne 0 ]]; then
    eq=$([[ $o -eq $n ]] && diff -q <(grep -v Debug "$OUT/old/$b.log" | tail -1) <(grep -v Debug "$OUT/new/$b.log" | tail -1) >/dev/null && echo same-failure || echo DIFFERENT)
  else
    eq=$(cmp -s "$OUT/old/$b.kicad_pcb" "$OUT/new/$b.kicad_pcb" && echo byte-identical || echo DIFFERENT)
  fi
  ho=$(sha256sum "$OUT/old/$b.kicad_pcb" 2>/dev/null | cut -c1-16 || echo -); hn=$(sha256sum "$OUT/new/$b.kicad_pcb" 2>/dev/null | cut -c1-16 || echo -)
  printf '%s\t%s\told_rc=%s\tnew_rc=%s\t%s\t%s\t%s\n' "$b" "$start" "$o" "$n" "$ho" "$hn" "$eq" | tee -a "$OUT/result.tsv"
done
! grep -q DIFFERENT "$OUT/result.tsv"
