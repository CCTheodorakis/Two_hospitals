"""Member A: build the hand-check sheet for hospital B's free-text rows.

WHAT "FREE TEXT" MEANS HERE
---------------------------
A row is free text when it has NO local code and NO ICD-10 code from the sender. There is
nothing to look up, so the mapping has to be guessed from the words. Our rule is:

    1. a lookup table of terms we decided by hand in Lab 3 (the 'manual' rows), and
    2. the SNOMED synonym lists plus the official ICD-10 map (the 'official_map' rows).
    Everything else stays unmapped, on purpose, with a reason.

The project brief asks us to measure how many rows the rule rescues and how many it gets
WRONG on a sample checked by hand. This script writes that sample.

WHY WE CHECK TERMS, NOT RANDOM ROWS
-----------------------------------
The rule is deterministic: the same words always get the same code. So one term is one
decision, and checking all 18 distinct terms checks all 151 rows. No random sample is
needed, and nothing is left out.

HOW THE SHEET IS USED
---------------------
1. This script writes project/mapping/handcheck/free_text_check.csv (open it in Excel).
2. A person who can judge the medicine fills in the three YOUR_ columns.
3. score_handcheck.py reads the filled sheet and counts rows that were rescued correctly,
   rescued wrongly, left unmapped rightly, and left unmapped wrongly.

Nothing here changes any input. Run:  python project/mapping/make_handcheck_sheet.py
(Warning: running it again overwrites a sheet you have already filled in, so it refuses
to run if the sheet has any YOUR_ answers, unless you pass --force.)
"""
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

# All paths come from paths.py, so these scripts run in the course repo and in the team repo.
from paths import CONCEPT_MAP, HANDCHECK as OUT_DIR, LAB3, MAP, ROOT, VEXT, W6
OUT = OUT_DIR / "free_text_check.csv"

# Our own reading of the Greek terms. A Greek speaker must confirm these (they are NOT final).
GREEK_READING = {
    "υπέρταση": "hypertension",
    "yπέρταση": "hypertension (the first letter is a Latin y, not a Greek upsilon)",
    "παρακολούθηση": "monitoring / follow-up",
    "χωρίσ ευρήματα": "without findings (the original is spelled χωρίς; the final ς became σ when we tidied the text)",
}

COLUMNS = ["term_no", "term", "greek_reading_to_confirm", "rows", "patients", "settings_seen",
           "example_rows", "our_icd10_code", "icd10_title", "our_standard_concept", "match_type",
           "decided_by", "why_we_chose_it", "YOUR_VERDICT", "YOUR_CORRECT_CODE_IF_WRONG", "YOUR_COMMENT"]


def norm(text):
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    if OUT.exists() and "--force" not in sys.argv:
        filled = [r for r in read(OUT) if any(r[c].strip() for c in COLUMNS if c.startswith("YOUR_"))]
        if filled:
            sys.exit(f"{OUT} already has {len(filled)} answered row(s). Not overwriting. "
                     f"Use --force only if you really want to start again.")

    pl = read(LAB3 / "data" / "problem_list.csv")
    cm = read(CONCEPT_MAP)
    s2c = {(r["source_code"], r["source_term"]): r for r in read(MAP)}
    titles = {r["code"]: r["title"] for r in read(LAB3 / "vocab" / "icd10_subset.csv")}
    names = {r["concept_id"]: r["concept_name"] for r in read(W6 / "concept.csv")}
    names.update({r["concept_id"]: r["concept_name"] for r in read(VEXT / "concept.csv")})
    assert len(pl) == len(cm) == 651

    # Free-text rows: no local code and no ICD-10 from the sender.
    groups = defaultdict(list)
    for p, m in zip(pl, cm):
        assert m["source_term"] == norm(p["local_term"])          # rows line up by position
        if p["local_code"] == "" and p["icd10_source"] == "":
            groups[m["source_term"]].append((p, m))
    n_rows = sum(len(v) for v in groups.values())
    assert n_rows == 151 and len(groups) == 18, (n_rows, len(groups))

    records = []
    for term, items in groups.items():
        p0, m0 = items[0]
        assert len({m["target_code"] for _, m in items}) == 1, "one term must have one decision"
        code = m0["target_code"]
        s = s2c[(m0["source_code"] or term, term)]
        std = names.get(s["target_concept_id"], "none (concept_id 0)") if code else "none"
        settings = ", ".join(f"{k} {v}" for k, v in Counter(p["recorded_by"] for p, _ in items).most_common())
        examples = "; ".join(f"{p['row_id']} {p['recorded_date']} {p['recorded_by']}" for p, _ in items[:3])
        records.append({
            "term": term,
            "greek_reading_to_confirm": GREEK_READING.get(term, ""),
            "rows": len(items),
            "patients": len({p["patient_ref"] for p, _ in items}),
            "settings_seen": settings,
            "example_rows": examples,
            "our_icd10_code": code or "(none: left unmapped)",
            "icd10_title": titles.get(code, ""),
            "our_standard_concept": std,
            "match_type": m0["equivalence"] if code else "unmapped",
            "decided_by": m0["via"] if code else "left unmapped on purpose",
            "why_we_chose_it": m0["reason"] if code else f"Left unmapped because: {m0['unmapped_reason']}",
            "YOUR_VERDICT": "", "YOUR_CORRECT_CODE_IF_WRONG": "", "YOUR_COMMENT": "",
        })
    # Mapped terms first (biggest first), then the ones we left unmapped.
    records.sort(key=lambda r: (r["our_icd10_code"].startswith("("), -r["rows"], r["term"]))
    for i, r in enumerate(records, 1):
        r["term_no"] = i

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # utf-8-sig adds a marker so Excel shows the Greek letters correctly.
    with open(OUT, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(records)
    mapped = [r for r in records if not r["our_icd10_code"].startswith("(")]
    print(f"wrote {OUT}")
    print(f"{len(records)} terms covering {n_rows} rows: {len(mapped)} mapped "
          f"({sum(r['rows'] for r in mapped)} rows), {len(records) - len(mapped)} left unmapped "
          f"({sum(r['rows'] for r in records if r not in mapped)} rows)")


if __name__ == "__main__":
    main()
