#!/usr/bin/env python3
"""Quick look: how many B patients carry each target condition, in one or more databases.

    python etl/compare_b.py lectures/week06/cdm.db build/sens_icd.db

This is NOT the official analysis (that is the shared SQL query in analysis/).
It only shows how far a sensitivity run moves B's counts. Descendants count,
through concept_ancestor, and patients are counted once however many rows or
settings they appear in.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl_b

B = etl_b.B_PERSON_BASE
# standard concept ids; COPD has no concept in the vocabulary, so it is absent
TARGETS = {
    "type 2 diabetes": 201826,
    "essential hypertension": 320128,
    "asthma": 2100000101,
}


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    dbs = sys.argv[1:]
    columns = {}
    for db in dbs:
        con = sqlite3.connect(db)
        denom = con.execute(
            "SELECT count(*) FROM (SELECT person_id FROM condition_occurrence WHERE person_id >= ? "
            "UNION SELECT person_id FROM observation WHERE person_id >= ?)", (B, B)).fetchone()[0]
        col = {"patients with any problem (denominator)": (denom, None)}
        for name, cid in TARGETS.items():
            n = con.execute(
                "SELECT count(DISTINCT person_id) FROM condition_occurrence WHERE person_id >= ? "
                "AND (condition_concept_id = ? OR condition_concept_id IN "
                "(SELECT descendant_concept_id FROM concept_ancestor WHERE ancestor_concept_id = ?))",
                (B, cid, cid)).fetchone()[0]
            col[name] = (n, 100.0 * n / denom if denom else 0.0)
        columns[db] = col
        con.close()

    width = 40
    print("Hospital B, patients (not rows)")
    print("%-*s" % (width, "") + "".join("%-26s" % Path(d).name[:24] for d in dbs))
    for name in columns[dbs[0]]:
        line = "%-*s" % (width, name)
        for d in dbs:
            n, pct = columns[d][name]
            line += "%-26s" % ("%d" % n if pct is None else "%d  (%.1f%%)" % (n, pct))
        print(line)


if __name__ == "__main__":
    main()
