#!/usr/bin/env bash
# Rebuilds every analysis of the MuJoCo 4.2.0 rerun and the Hermes runs from the raw records, then checks that
# the 3.17.0 results are unchanged and that episode.py, analyze.py and plan.py still offer the names other
# scripts import from them. Run from Git Bash on Windows:
#   bash finalize.sh [<sha256 list of results/ taken before the rerun>]
set -u
cd "$(dirname "$0")"
PY="$(pwd)/../../.venv-mj4/Scripts/python.exe"     # MuJoCo 4.2.0, with matplotlib
OLD="$(pwd)/../../.venv/Scripts/python.exe"        # MuJoCo 3.17.0, the venv the original sweep used
FOLLOWERS=mj4,mj317,mj4-look,mj4-c6m0,mj4-c0m2,mj4-c0m0

echo "== sweep analysis (MuJoCo 4.2.0)"
$PY analyze.py --results results_mj4 --out results_mj4/analysis > results_mj4/analysis_stdout.txt 2> results_mj4/analysis_stderr.txt
tail -3 results_mj4/analysis_stdout.txt

echo "== version comparison"
$PY compare_versions.py

echo "== independent recounts (no analyze.py)"
$PY -I checks/mj4/recount.py results/results.jsonl | tee checks/mj4/recount_317.json
$PY -I checks/mj4/recount.py results_mj4/results.jsonl | tee checks/mj4/recount_mj4.json

echo "== Hermes scoring"
(cd hermes && $PY score.py --prefix main --max-k 39 --out analysis_k0-39 \
  && $PY score.py --prefix main --min-k 40 --out analysis_k40-up \
  && $PY score.py --prefix main --out analysis_all)

echo "== scripted follower report"
(cd hermes && $PY scripted_report.py --runs "$FOLLOWERS")

echo "== combined figure"
$PY make_figure.py

echo "== SQLite database of every record (not committed; rebuilt here)"
$PY build_db.py | tail -1

if [ $# -ge 1 ]; then
  echo "== results/ unchanged?"
  if sha256sum --quiet -c "$1"; then echo "results/ unchanged: all $(wc -l < "$1") files match"; else echo "RESULTS CHANGED"; fi
fi

echo "== the module interface, under the 3.17 venv"
$OLD -c "
import sys; sys.path.insert(0, '.')
import episode, analyze, plan
from so101_host.model import BLOCK_POS
need = {'episode': ['main_bench', 'pick', 'rehearse', 'run_episode'],
        'analyze': ['load', 'A', 'B', 'C', 'D', 'whole_seeds', 'episodes', 'cid', 'BOOT_SEED', 'BOOTSTRAP', 'paired'],
        'plan': ['condition', 'LOOK', 'RIZ']}
missing = [f'{m}.{n}' for m, ns in need.items() for n in ns if not hasattr(sys.modules[m], n)]
print('imports resolve; missing:', missing or 'none')
"
