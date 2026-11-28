#!/usr/bin/env python3
"""How well does our mapping agree with the ICD-10 codes hospital B already carries?

    python etl/icd_agreement.py                  # lectures/week06/cdm.db
    python etl/icd_agreement.py --db build/cdm_b.db

For the 210 rows that carry an ICD-10 code, compare it with the ICD-10 concept our
mapping attached. "Different code" is not the same as "wrong": the sending system
may record a category (J02) where the official map is more specific (J02.9).
Also splits the unmapped tail into its two causes.
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl_b

B = etl_b.B_PERSON_BASE


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(etl_b.DEFAULT_DB))
    ap.add_argument("--problem-list", default=str(etl_b.PROBLEM_LIST))
    args = ap.parse_args()
    con = sqlite3.connect(args.db)
    src = etl_b.read_problem_list(Path(args.problem_list))

    verdicts, pairs = Counter(), Counter()
    for r in src:
        icd = (r["icd10_source"] or "").strip().upper()
        if not icd:
            continue
        rid = etl_b.B_ROW_BASE + etl_b.row_number(r["row_id"])
        row = con.execute(
            "SELECT condition_source_concept_id FROM condition_occurrence "
            "WHERE condition_occurrence_id = ? AND person_id >= ? UNION ALL "
            "SELECT observation_source_concept_id FROM observation "
            "WHERE observation_id = ? AND person_id >= ?", (rid, B, rid, B)).fetchone()
        sc = row[0] if row else 0
        found = con.execute("SELECT concept_code FROM concept WHERE concept_id = ?",
                            (sc,)).fetchone() if sc else None
        ours = found[0].upper() if found else ""
        if not ours:
            verdict = "our mapping attached no ICD-10 concept"
        elif ours == icd:
            verdict = "same code"
        elif ours[:3] == icd[:3]:
            verdict = "same category, different specificity"
        else:
            verdict = "different category"
        verdicts[verdict] += 1
        if verdict != "same code":
            pairs[((r["local_code"] or "(no code)"), icd, ours or "-")] += 1

    n = sum(verdicts.values())
    print("ICD-10 given in the source: %d rows" % n)
    for verdict, k in verdicts.most_common():
        print("  %-42s %4d  %5.1f%%" % (verdict, k, 100.0 * k / n if n else 0))
    print("\nRows that differ, by (local code, source ICD-10, our ICD-10), top 15:")
    for (local, icd, ours), k in pairs.most_common(15):
        print("  %-14s source %-7s ours %-7s %4d" % (local[:14], icd, ours, k))

    both = con.execute(
        "SELECT sum(condition_source_concept_id <> 0), sum(condition_source_concept_id = 0) "
        "FROM condition_occurrence WHERE person_id >= ? AND condition_concept_id = 0", (B,)
    ).fetchone()
    print("\nThe unmapped tail (concept_id 0), by cause:")
    print("  ICD-10 concept found, no standard concept   %4d" % (both[0] or 0))
    print("  no ICD-10 concept either                    %4d" % (both[1] or 0))
    con.close()


if __name__ == "__main__":
    main()
