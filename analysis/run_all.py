import csv
import sqlite3
from pathlib import Path

db_path = Path("cdm.db")
out_dir = Path("outputs")
out_dir.mkdir(exist_ok=True)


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

dump_query(
    cur,
    Path("analysis/results_table.sql").read_text(encoding="utf-8"),
    "results_table.csv",
)
dump_query(
    cur,
    Path("analysis/unmapped.sql").read_text(encoding="utf-8"),
    "unmapped.csv",
)
dump_query(
    cur,
    Path("analysis/sensitivity.sql").read_text(encoding="utf-8"),
    "sensitivity.csv",
)

# decompose.sql has 4 SELECT statements separated by ;
decomp_parts = [
    s.strip()
    for s in Path("analysis/decompose.sql")
    .read_text(encoding="utf-8")
    .split(";")
    if s.strip()
]
decomp_names = [
    "decompose_window.csv",
    "decompose_setting.csv",
    "decompose_unmapped.csv",
    "decompose_population.csv",
]
for sql, name in zip(decomp_parts, decomp_names):
    dump_query(cur, sql, name)

con.close()