"""Member A: the data quality and utility label for R2 (Week 11, Article 78).

WHAT IT DOES
  Measures the pooled CDM (hospital A in the 2024-2025 window, plus hospital B) on the five
  quality dimensions taught in Week 11, once per site and once pooled, and gives each
  dimension a grade. It is the same method as lectures/week11/catalogue.py, applied to our
  database instead of the Lab 1 files.

  Each dimension scores as its WORST check. The mean is printed next to it so the choice can
  be argued with. Grades: A at 95, B at 85, C at 70, D at 50, E below.

READS   lectures/week06/cdm.db   (build it first: bash run_pipeline.sh)
        mapping/report/preset_check.csv   (B: the sender's own ICD-10 codes against ours)
WRITES  mapping/report/r2_label.csv  and  mapping/report/r2_label.md
        Nothing in the database is changed (it is opened read-only).

THE PROBLEM ROWS
  Same rule as analysis/results_table.sql, so the numbers describe the data the question uses:
  rows of condition_occurrence and observation between 2024-01-01 and 2025-12-31. At A only
  observations of the problem-list type count (A's other observations are surveys). Every
  observation row at B is a problem entry.

HOW TO RUN
  python mapping/r2_label.py
"""
import csv
import sqlite3
import statistics as st
import sys
from datetime import date

# All paths come from paths.py, so this runs in the course repo and in the team repo.
from paths import REPORT, ROOT

DB = ROOT / "lectures" / "week06" / "cdm.db"
PRESET = REPORT / "preset_check.csv"

WINDOW = ("2024-01-01", "2025-12-31")
TODAY = date(2026, 11, 30)          # the reference date of the Week 11 label (Monday of Week 11)
B_BASE = 1_000_000_000_000_000      # B person_ids start here (etl_b.py); everything below is A
PROBLEM_LIST_TYPE = 2000000026      # "EHR problem list entry"
GRADES = [(95.0, "A"), (85.0, "B"), (70.0, "C"), (50.0, "D"), (0.0, "E")]
DIMENSIONS = ["completeness", "correctness", "concordance", "plausibility", "currency"]


def grade(score):
    return next(letter for threshold, letter in GRADES if score >= threshold)


def pct(passed, checked):
    return 100.0 * passed / checked if checked else 0.0


def main():
    if not DB.exists():
        sys.exit(f"Cannot find {DB}\nBuild it first, from the repository root: bash run_pipeline.sh")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)     # read-only
    one = lambda sql, *a: con.execute(sql, a).fetchone()[0]

    # ---- the problem rows of the window, from both tables, tagged with their site -------------
    con.execute("""CREATE TEMP TABLE problems AS
        SELECT person_id, condition_concept_id AS concept_id, condition_start_date AS d,
               CASE WHEN person_id >= ? THEN 'B' ELSE 'A' END AS site
        FROM condition_occurrence WHERE condition_start_date BETWEEN ? AND ?
        UNION ALL
        SELECT person_id, observation_concept_id, observation_date,
               CASE WHEN person_id >= ? THEN 'B' ELSE 'A' END
        FROM observation WHERE observation_date BETWEEN ? AND ?
          AND (observation_type_concept_id = ? OR person_id >= ?)""",
                (B_BASE, *WINDOW, B_BASE, *WINDOW, PROBLEM_LIST_TYPE, B_BASE))
    con.execute("CREATE TEMP TABLE cohort AS SELECT DISTINCT site, person_id FROM problems")

    # ---- B: the sender's own ICD-10 codes against ours (from the mapping report) ----------------
    with open(PRESET, newline="", encoding="utf-8") as fh:
        preset = list(csv.DictReader(fh))
    p_rows = sum(int(r["rows"]) for r in preset)
    p_same = sum(int(r["rows"]) for r in preset if r["verdict"] == "agree, same code")
    p_cat = sum(int(r["rows"]) for r in preset if r["verdict"] == "agree at category level")
    assert p_rows == 210 and (p_same, p_cat) == (118, 53), "preset_check.csv is not the 210-row table"

    checks = {"A": [], "B": []}          # site -> list of (dimension, label, passed, checked)

    def add(site, dim, label, passed, checked):
        checks[site].append((dim, label, passed, checked))

    for site in ("A", "B"):
        n_pat = one("SELECT count(*) FROM cohort WHERE site=?", site)
        n_rows = one("SELECT count(*) FROM problems WHERE site=?", site)
        in_site = "person_id >= %d" % B_BASE if site == "B" else "person_id < %d" % B_BASE

        # COMPLETENESS: is the value there at all
        add(site, "completeness", "patients with a known sex",
            one("SELECT count(*) FROM person p JOIN cohort c USING(person_id) "
                "WHERE c.site=? AND p.gender_concept_id <> 0", site), n_pat)
        add(site, "completeness", "patients with a known year of birth",
            one("SELECT count(*) FROM person p JOIN cohort c USING(person_id) "
                "WHERE c.site=? AND p.year_of_birth > 0", site), n_pat)
        add(site, "completeness", "problem rows with a date",
            one("SELECT count(*) FROM problems WHERE site=? AND d IS NOT NULL AND d <> ''", site), n_rows)

        # CORRECTNESS: is the value a legal value (a concept of the vocabulary, not 0)
        add(site, "correctness", "person identifiers unique",
            one(f"SELECT count(DISTINCT person_id) FROM person WHERE {in_site}"),
            one(f"SELECT count(*) FROM person WHERE {in_site}"))
        add(site, "correctness", "problem rows with a standard concept (not concept_id 0)",
            one("SELECT count(*) FROM problems WHERE site=? AND concept_id <> 0", site), n_rows)
        add(site, "correctness", "problem concepts that exist in the concept table",
            one("SELECT count(*) FROM problems p WHERE p.site=? AND (p.concept_id = 0 OR "
                "EXISTS (SELECT 1 FROM concept c WHERE c.concept_id = p.concept_id))", site), n_rows)

        # PLAUSIBILITY: could the value be true
        add(site, "plausibility", "problem date is not in the future",
            one("SELECT count(*) FROM problems WHERE site=? AND d <= ?", site, TODAY.isoformat()), n_rows)
        add(site, "plausibility", "problem date inside the patient's observation period",
            one("""SELECT count(*) FROM problems p JOIN observation_period o USING(person_id)
                   WHERE p.site=? AND p.d BETWEEN o.observation_period_start_date
                                              AND o.observation_period_end_date""", site), n_rows)
        add(site, "plausibility", "observation period longer than one day",
            one("""SELECT count(*) FROM cohort c JOIN observation_period o USING(person_id)
                   WHERE c.site=? AND o.observation_period_end_date > o.observation_period_start_date""",
                site), n_pat)

        # CURRENCY: how old is the most recent record (living patients; B has no death data)
        for years in (1, 2):
            limit = date(TODAY.year - years, TODAY.month, TODAY.day).isoformat()
            add(site, "currency",
                f"living patient has a problem row inside {years} year" + ("s" if years > 1 else ""),
                one("""SELECT count(*) FROM (SELECT person_id, max(d) AS last FROM problems WHERE site=?
                       GROUP BY person_id) WHERE last >= ?
                       AND person_id NOT IN (SELECT person_id FROM death)""", site, limit),
                one("""SELECT count(*) FROM cohort WHERE site=?
                       AND person_id NOT IN (SELECT person_id FROM death)""", site))

    # CONCORDANCE: do two records of the same fact agree. The two sites have different evidence.
    # A: the source code written on the row is the code of the concept it was mapped to.
    # Only rows that HAVE a standard concept are checked here; unmapped rows are already
    # counted under correctness, and counting them again would punish the same fault twice.
    add("A", "concordance", "A: source code is the code of the concept it was mapped to",
        one("""SELECT count(*) FROM condition_occurrence co JOIN concept c ON c.concept_id = co.condition_concept_id
               WHERE co.person_id < ? AND co.condition_start_date BETWEEN ? AND ?
                 AND co.condition_concept_id <> 0
                 AND c.concept_code = co.condition_source_value""", B_BASE, *WINDOW),
        one("""SELECT count(*) FROM condition_occurrence WHERE person_id < ?
               AND condition_start_date BETWEEN ? AND ? AND condition_concept_id <> 0""", B_BASE, *WINDOW))
    # B: the sender pre-filled an ICD-10 code on 210 rows; does our independent code agree?
    add("B", "concordance", "B: sender's ICD-10 code agrees with ours, at least at category level",
        p_same + p_cat, p_rows)
    add("B", "concordance", "B: sender's ICD-10 code is exactly our code",
        p_same, p_rows)

    # ---- self-checks: tie these numbers to the numbers already in the reports --------------------
    assert one("SELECT count(*) FROM cohort WHERE site='A'") == 131, "A cohort must be 131 (results_table.csv)"
    assert one("SELECT count(*) FROM cohort WHERE site='B'") == 458, "B cohort must be 458"
    assert one("SELECT count(*) FROM problems WHERE site='B'") == 651, "B problem rows must be 651"
    assert one("SELECT count(*) FROM problems WHERE site='B' AND concept_id = 0") == 134, \
        "B concept_id 0 rows must be 134 (mapping report: 20.6%)"
    for site in checks:
        for dim, label, passed, checked in checks[site]:
            assert 0 <= passed <= checked and checked > 0, (site, label, passed, checked)

    # ---- pooled = the same check summed over the sites where it exists ----------------------------
    pooled = {}
    for site in checks:
        for dim, label, passed, checked in checks[site]:
            key = (dim, label)
            p0, c0 = pooled.get(key, (0, 0))
            pooled[key] = (p0 + passed, c0 + checked)
    checks["pooled"] = [(d, l, p, c) for (d, l), (p, c) in pooled.items()]

    # ---- score every dimension: worst check, mean of the checks ----------------------------------
    table, rows_csv = [], []
    for site in ("A", "B", "pooled"):
        for dim in DIMENSIONS:
            rates = [(pct(p, c), l, p, c) for d, l, p, c in checks[site] if d == dim]
            worst, mean = min(rates), st.mean(r[0] for r in rates)
            table.append((site, dim, worst[0], worst[1], mean))
        for dim, label, passed, checked in checks[site]:
            rows_csv.append({"site": site, "dimension": dim, "check": label, "passing": passed,
                             "checked": checked, "rate_pct": f"{pct(passed, checked):.2f}",
                             "grade": grade(pct(passed, checked))})

    REPORT.mkdir(parents=True, exist_ok=True)
    with open(REPORT / "r2_label.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows_csv[0]))
        w.writeheader()
        w.writerows(rows_csv)

    md = ["# R2 label numbers (Article 78, five dimensions)", "",
          f"Pooled CDM, problem rows {WINDOW[0]} to {WINDOW[1]}; reference date for currency {TODAY}. "
          "Each dimension scores as its worst check; the mean is shown beside it.", "",
          "| site | dimension | worst check | worst | grade | mean | grade |", "|---|---|---|---|---|---|---|"]
    for site, dim, worst, label, mean in table:
        md.append(f"| {site} | {dim} | {label} | {worst:.2f}% | {grade(worst)} | {mean:.2f}% | {grade(mean)} |")
    md += ["", "Label of a site = its worst dimension (the lowest of the five):", ""]
    for site in ("A", "B", "pooled"):
        scores = [t[2] for t in table if t[0] == site]
        md.append(f"- **{site}**: {grade(min(scores))} (worst dimension {min(scores):.2f}%), "
                  f"on the mean of the five dimensions {grade(st.mean(scores))}")
    md += ["", "## Every check", "", "| site | dimension | check | passing | checked | rate | grade |",
           "|---|---|---|---|---|---|---|"]
    md += [f"| {r['site']} | {r['dimension']} | {r['check']} | {r['passing']} | {r['checked']} | "
           f"{r['rate_pct']}% | {r['grade']} |" for r in rows_csv]
    (REPORT / "r2_label.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"{'site':7} {'dimension':13} {'worst':>8} {'grade':>5} {'mean':>8} {'grade':>5}  worst check")
    for site, dim, worst, label, mean in table:
        print(f"{site:7} {dim:13} {worst:7.2f}% {grade(worst):>5} {mean:7.2f}% {grade(mean):>5}  {label}")
    print(f"wrote {REPORT / 'r2_label.md'}")


if __name__ == "__main__":
    main()
