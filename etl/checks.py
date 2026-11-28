#!/usr/bin/env python3
"""Checks the Week 6 characterise.py does not make for a SECOND site.

    python etl/checks.py                       # lectures/week06/cdm.db (A + B)
    python etl/checks.py --db build/cdm_b.db   # B on its own

The Week 6 checks compare dates with birth and death, expect a visit on every
condition and expect a mapped gender. None of that can be evaluated at hospital
B, which has no birth dates, no visits and no sex. Those checks pass or fail for
the wrong reason there, so this file says what is true instead.

status: pass / FAIL = a check with a threshold; info = a number to report.
"""

from __future__ import annotations

import argparse
import csv
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import etl_b                                    # constants, so they cannot drift

B = etl_b.B_PERSON_BASE


def scalar(con, sql, *params):
    return con.execute(sql, params).fetchone()[0]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default=str(etl_b.DEFAULT_DB))
    ap.add_argument("--problem-list", default=str(etl_b.PROBLEM_LIST))
    args = ap.parse_args()
    con = sqlite3.connect(args.db)

    src = etl_b.read_problem_list(Path(args.problem_list))
    n_src = len(src)
    n_refs = len({r["patient_ref"].strip() for r in src if r["patient_ref"].strip()})
    setting_ids = tuple(etl_b.SETTING_IDS.values()) + (etl_b.SETTING_UNKNOWN,)
    ph = ",".join("?" * len(setting_ids))

    results = []

    def check(kind, name, failing, fails=True):
        results.append((kind, name, failing, "FAIL" if (failing and fails) else "pass"))

    def info(name, value):
        results.append(("info", name, value, "info"))

    n_b = scalar(con, "SELECT count(*) FROM person WHERE person_id >= ?", B)
    n_cond = scalar(con, "SELECT count(*) FROM condition_occurrence WHERE person_id >= ?", B)
    n_obs = scalar(con, "SELECT count(*) FROM observation WHERE person_id >= ?", B)

    # ---- own checks that matter for a second site --------------------------
    check("site", "id ranges of A and B do not overlap",
          scalar(con, "SELECT count(*) FROM person WHERE (care_site_id = 2 AND person_id < ?) "
                      "OR (care_site_id = 1 AND person_id >= ?)", B, B))
    check("site", "every person has a care_site",
          scalar(con, "SELECT count(*) FROM person WHERE care_site_id IS NULL"))
    check("completeness", "B persons = distinct patient_ref in the source", abs(n_b - n_refs))
    check("completeness", "B source rows = rows loaded (condition + observation)",
          abs(n_src - (n_cond + n_obs)))
    check("conformance", "every B row has a setting type concept",
          scalar(con, "SELECT count(*) FROM condition_occurrence WHERE person_id >= ? "
                      "AND condition_type_concept_id NOT IN (%s)" % ph, B, *setting_ids)
          + scalar(con, "SELECT count(*) FROM observation WHERE person_id >= ? "
                        "AND observation_type_concept_id NOT IN (%s)" % ph, B, *setting_ids))
    check("conformance", "every B row keeps its source value",
          scalar(con, "SELECT count(*) FROM condition_occurrence WHERE person_id >= ? "
                      "AND (condition_source_value IS NULL OR condition_source_value = '')", B)
          + scalar(con, "SELECT count(*) FROM observation WHERE person_id >= ? "
                        "AND (observation_source_value IS NULL OR observation_source_value = '')", B))
    zero = scalar(con, "SELECT count(*) FROM condition_occurrence WHERE person_id >= ? "
                       "AND condition_concept_id = 0", B)
    share = zero / n_cond if n_cond else 0.0
    check("completeness", "B conditions unmapped under 20%% (is %.1f%%)" % (100 * share),
          zero if share >= 0.20 else 0)

    # ---- numbers to report, not thresholds ---------------------------------
    info("A persons / B persons", "%d / %d" % (
        scalar(con, "SELECT count(*) FROM person WHERE person_id < ?", B), n_b))
    info("B rows with concept_id 0", zero)
    info("B patients whose EVERY row is unmapped", scalar(con, """
        SELECT count(*) FROM (SELECT person_id FROM condition_occurrence
          WHERE person_id >= ? GROUP BY person_id
          HAVING sum(condition_concept_id <> 0) = 0)""", B))
    info("B persons with unknown sex AND year of birth", scalar(con,
         "SELECT count(*) FROM person WHERE person_id >= ? AND gender_concept_id = 0 "
         "AND year_of_birth = ?", B, etl_b.UNKNOWN_YEAR_OF_BIRTH))
    rows_mapped = scalar(con, "SELECT count(*) FROM condition_occurrence WHERE person_id >= ? "
                              "AND condition_concept_id <> 0", B)
    pairs = scalar(con, "SELECT count(*) FROM (SELECT DISTINCT person_id, condition_concept_id "
                        "FROM condition_occurrence WHERE person_id >= ? "
                        "AND condition_concept_id <> 0)", B)
    info("mapped condition rows / distinct (patient, condition)", "%d / %d" % (rows_mapped, pairs))
    info("(patient, condition) pairs recorded in 2+ settings", scalar(con, """
        SELECT count(*) FROM (SELECT person_id, condition_concept_id
          FROM condition_occurrence WHERE person_id >= ? AND condition_concept_id <> 0
          GROUP BY 1, 2 HAVING count(DISTINCT condition_type_concept_id) > 1)""", B))
    info("B conditions with a visit (cannot be > 0: no visits in the source)", scalar(con,
         "SELECT count(*) FROM condition_occurrence WHERE person_id >= ? "
         "AND visit_occurrence_id IS NOT NULL", B))

    # ---- the going-further check: our mapping against B's own ICD-10 -------
    agree = disagree = nocode = 0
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
        code = con.execute("SELECT concept_code FROM concept WHERE concept_id = ?",
                           (sc,)).fetchone() if sc else None
        if not code:
            nocode += 1
        elif code[0].upper() == icd:
            agree += 1
        else:
            disagree += 1
    info("ICD-10 given in the source: agree / disagree / no source concept",
         "%d / %d / %d" % (agree, disagree, nocode))

    print("=" * 78)
    print("SECOND-SITE CHECKS  (%s)" % args.db)
    print("=" * 78)
    print("%-14s %-52s %8s  %s" % ("category", "check", "value", "status"))
    print("-" * 78)
    for kind, name, value, status in results:
        print("%-14s %-52s %8s  %s" % (kind, name[:52], value, status))
    fails = sum(1 for r in results if r[3] == "FAIL")
    print("-" * 78)
    print("%d checks with a threshold, %d failing" % (
        sum(1 for r in results if r[0] != "info"), fails))
    con.close()
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
