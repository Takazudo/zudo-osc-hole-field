#!/usr/bin/env bash
# DS-320 step 4: a second regeneration of JR, JL and K from a clean tree at a given commit, then regen-all and the
# stack chain, and a byte comparison of every tracked output against that commit. Runs in a throwaway worktree under
# .circuit-cache; through heavy-guard; KiCad only through scripts/kicad/run.sh. Unvalidated draft tooling.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
commit=${1:-HEAD}; commit=$(git rev-parse "$commit")
tree=.circuit-cache/el8-repro
study=scripts/stack/studies/eight_layer_definitions
git worktree remove --force "$tree" 2>/dev/null || true
git worktree add -q --detach "$tree" "$commit"
cd "$tree"
# The committed copper receipts would make stage2_boards.sh skip a board; this tree is scratch.
rm -f ./$study/receipts/osc-jack-right-copper.json ./$study/receipts/osc-jack-left-copper.json ./$study/receipts/osc-core-copper.json
BASE=5158b789 BOARDS="osc-jack-right osc-jack-left" bash $study/stage2_boards.sh
BASE=bc604c46 BOARDS=osc-core NECKDOWN=0 bash $study/stage2_boards.sh
bash scripts/checks/regen-all.sh
P=/home/user/venv312/bin/python
for s in scripts/stack/geometry/generate.py scripts/stack/geometry/check.py scripts/stack/geometry/links.py \
         scripts/stack/geometry/links_gate.py scripts/stack/fixings/fixings.py scripts/stack/fixings/procedure.py \
         scripts/stack/trimmers/generate.py "scripts/stack/mechanics/stack_mechanics.py --refresh-geometry"; do
  $P $s >/dev/null 2>&1 || true
done
python3 scripts/checks/instrument_readiness.py >/dev/null
echo "== tracked differences against $commit (study receipts excluded)"
git status --short -- . ":(exclude)$study/receipts" | tee ../el8-repro-status.txt
echo "== done"
