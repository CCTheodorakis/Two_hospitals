#!/usr/bin/env python3
"""Is hospital A exactly as the Week 6 ETL left it, after B has been loaded?

    python etl/verify_a.py                      # lectures/week06/cdm.db
    python etl/verify_a.py build/sens_icd.db

Compares the A side of every table with the baseline printed by the Week 6 load
report on 28 November 2026. Exit code 0 = unchanged, 1 = something moved.
"""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

B_PERSON_BASE = 10 ** 15          # same constant as etl_b.py

BASELINE = {
    "person": 1174,
    "observation_period": 1174,
    "visit_occurrence": 13550,
    "condition_occurrence": 2261,
    "drug_exposure": 1343,
    "measurement": 48822,
    "observation": 2461,
    "death": 68,
}


def main():
    db = Path(sys.argv[1]) if len(sys.argv) > 1 else \
        Path(__file__).resolve().parents[1] / "lectures" / "week06" / "cdm.db"
    if not db.exists():
        sys.exit("%s does not exist" % db)
    con = sqlite3.connect(db)
    bad = 0
    print("Hospital A side of %s" % db)
    print("%-22s %10s %10s" % ("table", "expected", "found"))
    for table, expected in BASELINE.items():
        found = con.execute("SELECT count(*) FROM %s WHERE person_id < ?" % table,
                            (B_PERSON_BASE,)).fetchone()[0]
        flag = "" if found == expected else "   <-- CHANGED"
        bad += found != expected
        print("%-22s %10d %10d%s" % (table, expected, found, flag))
    print("\nA is unchanged." if not bad else "\n%d table(s) differ from the baseline." % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
