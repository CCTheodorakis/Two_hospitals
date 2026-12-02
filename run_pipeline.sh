# Rebuilds every number of the project, from the repository root.
#   Docker:  docker compose exec -w /work jupyter bash run_pipeline.sh
#   Local:   bash run_pipeline.sh
# Stops if hospital A changes after B is loaded (verify_a.py is a gate).

set -euo pipefail

PY=${PYTHON:-python3}
LOG=reports/logs

need=(
  labs/lab01/data/patients.csv labs/lab01/data/conditions.csv
  labs/lab01/data/encounters.csv labs/lab01/data/observations.csv
  labs/lab01/data/medications.csv
  labs/lab03/data/problem_list.csv
  lectures/week06/etl.py lectures/week06/characterise.py lectures/week06/cdm/schema.sql
  vocab/source_to_concept_map.csv vocab/extensions/icd10/concept.csv
  etl/etl_b.py etl/checks.py etl/verify_a.py etl/icd_agreement.py etl/compare_b.py
)
missing=0
for f in "${need[@]}"; do
  [ -f "$f" ] || { echo "MISSING: $f"; missing=1; }
done
[ "$missing" = 0 ] || { echo "Run from the repository root, and commit the files listed above."; exit 1; }

mkdir -p build "$LOG"
step() { echo; echo "=================== $*"; }

step "1/8  Hospital A (Week 6 ETL, course code unchanged)"
$PY lectures/week06/etl.py | tee "$LOG/load_a.txt"
cp lectures/week06/cdm.db build/cdm_a.db

step "2/8  Week 6 quality checks on A alone"
$PY lectures/week06/characterise.py --db build/cdm_a.db --checks | tee "$LOG/dq_a_checks.txt" || true

step "3/8  Hospital B into the same database, then the gate"
$PY etl/etl_b.py | tee "$LOG/load_b.txt"
$PY etl/verify_a.py | tee "$LOG/verify_a.txt"
$PY etl/checks.py | tee "$LOG/checks_b.txt" || true
$PY etl/icd_agreement.py | tee "$LOG/icd_agreement.txt"

step "4/8  Hospital B alone, profiled with the Week 6 tools"
$PY etl/etl_b.py --standalone --db build/cdm_b.db > "$LOG/load_b_standalone.txt"
$PY lectures/week06/characterise.py --db build/cdm_b.db > "$LOG/dq_b_profile.txt"
$PY lectures/week06/characterise.py --db build/cdm_b.db --checks | tee "$LOG/dq_b_checks.txt" || true

step "5/8  Sensitivity databases (each is a copy; A must stay unchanged)"
$PY etl/etl_b.py --out build/sens_window.db  --op-mode window      > "$LOG/sens_window.txt"
$PY etl/etl_b.py --out build/sens_noroute.db --no-domain-routing   > "$LOG/sens_noroute.txt"
$PY etl/etl_b.py --out build/sens_exact.db   --exact-only          > "$LOG/sens_exact.txt"
$PY etl/etl_b.py --out build/sens_icd.db     --prefer-source-icd10 > "$LOG/sens_icd.txt"
for name in window noroute exact icd; do
  $PY etl/verify_a.py "build/sens_$name.db" > /dev/null
done
echo "all four sensitivity databases leave A unchanged"

step "6/8  How far B moves under each choice (patients, not rows)"
$PY etl/compare_b.py lectures/week06/cdm.db build/sens_window.db build/sens_noroute.db \
    build/sens_exact.db build/sens_icd.db | tee "$LOG/compare_b.txt"

step "7/8  Shared analysis (Rafail)"
if [ -f analysis/run_all.py ]; then
  $PY analysis/run_all.py || echo "analysis/run_all.py failed: check it with Rafail"
  # same queries on each sensitivity copy, into their own output folders
  for name in window noroute exact icd; do
    $PY analysis/run_all.py "build/sens_$name.db" "outputs/sens_$name" \
      || echo "analysis on sens_$name failed: check it with Rafail"
  done
else
  echo "analysis/run_all.py not found, skipped"
fi

step "8/8  Done"
echo "Logs: $LOG    Databases: build/    Combined CDM: lectures/week06/cdm.db"
