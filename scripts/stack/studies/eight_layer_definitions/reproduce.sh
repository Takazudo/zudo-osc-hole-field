#!/usr/bin/env bash
# DS-320 step 4 and DS-322 step 9: a second regeneration of JR, JL and K from a clean tree at a given commit, then
# regen-all, the stack chain, the thermal screen and the link-net allocation; then a byte comparison of every
# tracked file against that commit, written with the regenerated and committed sha256 of every output to
# receipts/reproducibility.json. Runs in a throwaway worktree under .circuit-cache, through heavy-guard; KiCad only
# through scripts/kicad/run.sh. The K candidates are copied from this worktree's own .circuit-cache.
# Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
root=$PWD
commit=$(git rev-parse "${1:-HEAD}")
tree=.circuit-cache/el8-repro
study=scripts/stack/studies/eight_layer_definitions
out=$root/$study/receipts/reproducibility.json
git worktree remove --force "$tree" 2>/dev/null || true
git worktree add -q --detach "$tree" "$commit"
for run in run2c run2h; do
  mkdir -p "$tree/.circuit-cache/mc04-k-replace/$run/fixed/board"
  cp ".circuit-cache/mc04-k-replace/$run/fixed/board/k-candidate.kicad_pcb" "$tree/.circuit-cache/mc04-k-replace/$run/fixed/board/"
done
cd "$tree"
# The committed copper receipts would make stage2_boards.sh skip a board; this tree is scratch.
rm -f ./$study/receipts/osc-jack-right-copper.json ./$study/receipts/osc-jack-left-copper.json ./$study/receipts/osc-core-copper.json
BASE=5158b789 BOARDS="osc-jack-right osc-jack-left" bash $study/stage2_boards.sh
BASE=bc604c46 BOARDS=osc-core NECKDOWN=0 bash $study/stage2_boards.sh
# stage2_boards.sh checked the older boards out into the index; compare files with the commit, not the index.
git reset -q
bash scripts/checks/regen-all.sh
P=/home/user/venv312/bin/python
codes="";failed=0
for s in scripts/stack/geometry/generate.py scripts/stack/geometry/check.py scripts/stack/geometry/links.py \
         scripts/stack/geometry/links_gate.py scripts/stack/geometry/link_net_allocation.py scripts/stack/fixings/fixings.py \
         scripts/stack/fixings/procedure.py scripts/stack/trimmers/generate.py \
         "scripts/stack/mechanics/stack_mechanics.py --refresh-geometry" scripts/stack/thermal/extract_inputs.py \
         scripts/stack/thermal/thermal_readme.py; do
  rc=0; $P $s >/dev/null 2>"$root/.circuit-cache/el8-repro-stderr.txt" || rc=$?
  tb=$(grep -c Traceback "$root/.circuit-cache/el8-repro-stderr.txt" || true)
  codes+="$s=$rc=$tb"$'\n'
  # check.py exits 1 by design after writing a report that lists errors (112 at the base); any other non-zero exit
  # or any traceback is a generator failure.
  if [ "$tb" != 0 ] || { [ "$rc" != 0 ] && ! { [ "$s" = scripts/stack/geometry/check.py ] && [ "$rc" = 1 ]; }; }; then failed=1; fi
done
python3 $study/refresh_pins.py $study/pins.json --check
python3 scripts/checks/instrument_readiness.py >/dev/null
python3 - "$commit" "$out" "$study/receipts" "$codes" <<'EOF'
import hashlib,json,subprocess,sys
commit,out,receipts,codes=sys.argv[1:]
files=subprocess.check_output(['git','ls-files','-z']).decode().split('\0')
files=[f for f in files if f and not f.startswith(receipts+'/')]
def committed(f):return hashlib.sha256(subprocess.check_output(['git','cat-file','blob',f'{commit}:{f}'])).hexdigest()
def current(f):
    try:return hashlib.sha256(open(f,'rb').read()).hexdigest()
    except FileNotFoundError:return None
changed=subprocess.check_output(['git','diff','--name-only',commit,'--','.',f':(exclude){receipts}']).decode().split()
untracked=subprocess.check_output(['git','ls-files','--others','--exclude-standard','--','.',f':(exclude){receipts}']).decode().split()
outputs=[f for f in files if f.startswith(('boards/osc-core/','boards/osc-jack-left/','boards/osc-jack-right/','design/boards/','design/partition/',
         'design/stack/','design/reports/','circuit/cad-receipts/'))]
rows={f:{'regenerated':current(f),'committed':committed(f)} for f in outputs}
for f in changed:rows.setdefault(f,{'regenerated':current(f),'committed':committed(f)})
for r in rows.values():r['equal']=r['regenerated']==r['committed']
gens={l.rsplit('=',2)[0]:{'exit':int(l.rsplit('=',2)[1]),'traceback':l.rsplit('=',2)[2]!='0'} for l in codes.splitlines() if l}
report={'commit':commit,'generator_exit_codes':gens,'compare':'sha256 of each file in the regenerated tree against git cat-file blob <commit>:<path>; git diff --name-only <commit> after git reset',
        'tracked_files_compared':len(files),'differing':sorted(changed),'untracked_new':sorted(untracked),
        'outputs_checked':len(rows),'outputs_differing':sorted(f for f,r in rows.items() if not r['equal']),'sha256':rows}
open(out,'w').write(json.dumps(report,indent=1,sort_keys=True)+'\n')
print('differing:',report['differing'] or 'none');print('untracked:',report['untracked_new'] or 'none')
EOF
[ "$failed" = 0 ] || { echo "== a stack generator failed (see generator_exit_codes)"; exit 1; }
echo "== done"
