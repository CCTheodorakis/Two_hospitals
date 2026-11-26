"""Member A: score the filled-in hand-check sheet.

READS   project/mapping/handcheck/free_text_check.csv, after a person has filled in YOUR_VERDICT.
WRITES  handcheck_results.md and handcheck_results.csv next to the sheet.

THE ANSWERS THE SHEET ALLOWS (YOUR_VERDICT, one per term)
  correct   mapped term:   the ICD-10 code we gave is right.
            unmapped term: right to leave it unmapped.
  wrong     mapped term:   the code is wrong (write the right code in YOUR_CORRECT_CODE_IF_WRONG).
            unmapped term: it should have been mapped (write the code to use).
  unsure    the checker cannot tell. Counted separately, never silently as correct.

WHAT IS COUNTED
  Rows and patients are counted separately; patient counts are never added up across groups.
  The headline is "of the rows our rule rescued, how many are right?". Because the rule gives
  one answer per term, one wrong term makes ALL its rows wrong, so we report the worst case
  too (every 'unsure' counted as wrong).

HOW TO RUN
  python project/mapping/score_handcheck.py                 (the real sheet)
  python project/mapping/score_handcheck.py --sheet FILE    (any sheet, for testing)
"""
import argparse
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

# All paths come from paths.py, so these scripts run in the course repo and in the team repo.
from paths import HANDCHECK, LAB3
DEFAULT_SHEET = HANDCHECK / "free_text_check.csv"
ALLOWED = {"correct", "wrong", "unsure"}


def read(path, encoding="utf-8-sig"):
    with open(path, newline="", encoding=encoding) as fh:
        return list(csv.DictReader(fh))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sheet", default=str(DEFAULT_SHEET))
    sheet_path = Path(ap.parse_args().sheet)
    sheet = read(sheet_path)

    # ---- 1. The sheet must be complete and use only the allowed words ----------
    problems = []
    for r in sheet:
        v = r["YOUR_VERDICT"].strip().lower()
        if v not in ALLOWED:
            problems.append(f"term {r['term_no']} ({r['term']}): verdict is '{r['YOUR_VERDICT']}', "
                            f"expected one of {sorted(ALLOWED)}")
        elif v == "wrong" and not r["YOUR_CORRECT_CODE_IF_WRONG"].strip():
            problems.append(f"term {r['term_no']} ({r['term']}): 'wrong' needs a code in "
                            f"YOUR_CORRECT_CODE_IF_WRONG")
    if problems:
        print("The sheet is not ready to score:")
        for p in problems:
            print("  -", p)
        sys.exit(1)

    # ---- 2. Patients per term, straight from the problem list -------------------
    patients = defaultdict(set)
    for p in read(LAB3 / "data" / "problem_list.csv", "utf-8"):
        if p["local_code"] == "" and p["icd10_source"] == "":
            patients[re.sub(r"\s+", " ", p["local_term"]).strip().casefold()].add(p["patient_ref"])

    # ---- 3. Sort the terms into the four outcomes -------------------------------
    outcome = defaultdict(list)       # (mapped?, verdict) -> list of sheet rows
    for r in sheet:
        mapped = not r["our_icd10_code"].startswith("(")
        outcome[(mapped, r["YOUR_VERDICT"].strip().lower())].append(r)

    def rows_of(rs):
        return sum(int(r["rows"]) for r in rs)

    def pats_of(rs):
        return len(set().union(*[patients[r["term"]] for r in rs])) if rs else 0

    total_rows = rows_of(sheet)
    mapped_rows = rows_of([r for r in sheet if not r["our_icd10_code"].startswith("(")])
    unmapped_rows = total_rows - mapped_rows
    table = []
    labels = {
        (True, "correct"): "Rescued by the rule, and right",
        (True, "wrong"): "Rescued by the rule, but WRONG",
        (True, "unsure"): "Rescued by the rule, checker unsure",
        (False, "correct"): "Left unmapped, and right to leave",
        (False, "wrong"): "Left unmapped, but should have been mapped",
        (False, "unsure"): "Left unmapped, checker unsure",
    }
    for key, label in labels.items():
        rs = outcome.get(key, [])
        table.append({"outcome": label, "terms": len(rs), "rows": rows_of(rs), "patients": pats_of(rs),
                      "which_terms": "; ".join(r["term"] for r in rs) or "-"})
    assert sum(t["rows"] for t in table) == total_rows, "every row must be in exactly one outcome"

    ok, bad, unsure = (rows_of(outcome.get((True, v), [])) for v in ("correct", "wrong", "unsure"))
    decided = ok + bad
    summary = [
        f"Free-text rows checked: {total_rows} ({len(sheet)} distinct terms, all of them).",
        f"The rule rescued {mapped_rows} rows ({100 * mapped_rows / total_rows:.1f}% of the free-text rows).",
        (f"Of those, {ok} are right and {bad} are wrong"
         + (f", and {unsure} are unsure" if unsure else "")
         + (f": {100 * ok / decided:.1f}% right among the rows the checker could judge." if decided else ".")),
        f"Worst case (unsure counted as wrong): {100 * ok / mapped_rows:.1f}% right." if mapped_rows else "",
        f"{unmapped_rows} rows were left unmapped; "
        f"{rows_of(outcome.get((False, 'wrong'), []))} of them should have been mapped.",
    ]
    fixes = [r for r in sheet if r["YOUR_VERDICT"].strip().lower() == "wrong"]

    # ---- 4. Write the results ---------------------------------------------------
    out_dir = sheet_path.parent
    with open(out_dir / "handcheck_results.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=["outcome", "terms", "rows", "patients", "which_terms"])
        w.writeheader()
        w.writerows(table)
    md = ["# Hand check of the free-text rule\n", *[f"- {s}" for s in summary if s], "",
          "Patient counts are per group and must not be added together.\n",
          "| outcome | terms | rows | patients | which terms |", "|---|---|---|---|---|"]
    md += [f"| {t['outcome']} | {t['terms']} | {t['rows']} | {t['patients']} | {t['which_terms']} |" for t in table]
    if fixes:
        md += ["", "## Corrections the checker asked for", "",
               "| term | we gave | checker says | comment |", "|---|---|---|---|"]
        md += [f"| {r['term']} | {r['our_icd10_code']} | {r['YOUR_CORRECT_CODE_IF_WRONG']} | "
               f"{r['YOUR_COMMENT']} |" for r in fixes]
    (out_dir / "handcheck_results.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(s for s in summary if s))
    for t in table:
        print(f"  {t['outcome']:46} {t['terms']:2d} terms {t['rows']:4d} rows {t['patients']:4d} patients")
    print(f"wrote {out_dir / 'handcheck_results.md'}")


if __name__ == "__main__":
    main()
