import csv
import re
import sqlite3
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]      # analysis/ sits directly under the repo root
HERE = REPO / "analysis"
# default: the combined A + B database; pass another path to run on a sensitivity copy
db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / "lectures" / "week06" / "cdm.db"
# second arg = where the csvs go, so a sensitivity run does not overwrite outputs/
out_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else REPO / "outputs"

if not db_path.exists():
    raise SystemExit("Database not found: %s\nBuild it first: bash run_pipeline.sh" % db_path)
out_dir.mkdir(parents=True, exist_ok=True)


def dump_query(cur, sql, csv_name):
    cur.execute(sql)
    cols = [d[0] for d in cur.description]
    rows = cur.fetchall()
    with (out_dir / csv_name).open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        w.writerows(rows)


con = sqlite3.connect(db_path)
cur = con.cursor()

# the mapping file is a CSV, not a CDM table; the free-text decomposition
# needs its coded/free-text label and equivalence. Normalise the key the same
# way etl_b.py does, because B keeps the source's case and spacing.
def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().casefold()

con.create_function("norm", 1, norm)
cur.execute("DROP TABLE IF EXISTS temp.b_map")
cur.execute("CREATE TEMP TABLE b_map (source_code TEXT, source_vocabulary_id TEXT, "
            "match_type TEXT, equivalence TEXT)")
with (REPO / "vocab" / "source_to_concept_map.csv").open(encoding="utf-8-sig", newline="") as f:
    map_rows = {
        (norm(r["source_code"]), r["source_vocabulary_id"], r["match_type"], r["equivalence"])
        for r in csv.DictReader(f)
    }
cur.executemany("INSERT INTO b_map VALUES (?,?,?,?)", sorted(map_rows))

dump_query(cur, (HERE / "results_table.sql").read_text(encoding="utf-8"), "results_table.csv")
dump_query(cur, (HERE / "unmapped.sql").read_text(encoding="utf-8"), "unmapped.csv")
dump_query(cur, (HERE / "sensitivity.sql").read_text(encoding="utf-8"), "sensitivity.csv")
dump_query(cur, (HERE / "mapping_comparison.sql").read_text(encoding="utf-8"),
           "mapping_comparison.csv")

# decompose.sql has 5 SELECT statements separated by ;
decomp_parts = [
    s.strip()
    for s in (HERE / "decompose.sql").read_text(encoding="utf-8").split(";")
    if s.strip()
]
decomp_names = [
    "decompose_window.csv",
    "decompose_setting.csv",
    "decompose_unmapped.csv",
    "decompose_population.csv",
    "decompose_free_text.csv",
]
# zip() would silently drop a query if a comment contained a stray ;
assert len(decomp_parts) == len(decomp_names), (
    "decompose.sql has %d statements, expected %d" % (len(decomp_parts), len(decomp_names)))
for sql, name in zip(decomp_parts, decomp_names):
    dump_query(cur, sql, name)

con.close()
print("wrote results to %s from %s" % (out_dir, db_path))