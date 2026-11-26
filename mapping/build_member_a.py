"""Member A: build the ICD-10 vocabulary rows and source_to_concept_map for hospital B.

WHAT THIS SCRIPT DOES, IN PLAIN WORDS
-------------------------------------
Hospital B writes diagnoses as local codes and free text. The database (OMOP) only
understands standard concept ids. So every row of B has to travel this road:

    local code or text  ->  ICD-10 code  ->  standard SNOMED concept  ->  concept_id

Our Lab 3 map already gives the first step (text -> ICD-10). This script adds the
second step (ICD-10 -> standard concept) and writes the files the ETL needs.

If a row cannot reach a standard concept, it gets concept_id 0. We KEEP those rows
and count them. We never drop them silently.

FILES IT READS (it never changes them)
  labs/lab03/concept_map.csv         the team's Lab 3 mapping, one line per B row
  labs/lab03/data/problem_list.csv   hospital B's data
  labs/lab03/vocab/icd10_subset.csv  the ICD-10 code titles
  lectures/week06/vocab/concept.csv  the Week 6 vocabulary (the standard concepts)

FILES IT WRITES
  project/vocab/extensions/icd10/concept.csv               new rows for the concept table
  project/vocab/extensions/icd10/concept_relationship.csv  new rows for the concept_relationship table
  project/vocab/extensions/icd10/concept_ancestor.csv      new rows for the concept_ancestor table
  project/vocab/source_to_concept_map.csv                  the map (one row per local code or term)

HOW TO RUN (from anywhere):  python project/mapping/build_member_a.py
Running it twice gives the same files.
"""
import csv
import re
from collections import defaultdict
from pathlib import Path

# ---------------------------------------------------------------------------
# Where things are. ROOT is the top folder of the repo.
# ---------------------------------------------------------------------------
# All paths come from paths.py, so these scripts run in the course repo and in the team repo.
from paths import CONCEPT_MAP, LAB3, ROOT, VEXT as OUT_V, VOCAB_OUT as OUT_M, W6

# ---------------------------------------------------------------------------
# New concept ids. Real OMOP ids stay below 2,000,000,000. Week 6 already uses
# 2,000,000,001 to 2,000,000,031, so we start higher to avoid any clash.
#   2,100,000,xxx  ours (ICD-10 concepts and one extra standard concept)
#   2,200,000,xxx  Kitsos (the setting types: clinic, letter, ED, ward)
# ---------------------------------------------------------------------------
ICD_BASE = 2_100_000_000
ASTHMA_ID = ICD_BASE + 101          # the one standard concept we add (see below)
START, END = "1970-01-01", "2099-12-31"   # "valid forever", same as Week 6

# ---------------------------------------------------------------------------
# Step 2 of the road: which standard SNOMED concept does each ICD-10 code point to?
# We read the shipped official map backwards (it goes SNOMED -> ICD-10).
# The value is the SNOMED code (not the OMOP id; we look the id up later).
# ---------------------------------------------------------------------------
ICD_TO_SNOMED = {
    "I10": "59621000",     # essential hypertension (official map: equivalent)
    "E11": "44054006",     # type 2 diabetes. The official map says E11.9, but that adds
                           # "without complications", which nobody wrote, so we use E11
    "D64.9": "271737000",  # anaemia
    "E66.9": "162864005",  # obesity (BMI 30+)
    "E78.5": "55822004",   # hyperlipidaemia
    "J02.9": "195662009",  # acute viral pharyngitis
    "J32.9": "40055000",   # chronic sinusitis
    "J45.9": "195967001",  # ASTHMA: Week 6 only has "Childhood asthma", which would claim an
                           # age group nobody wrote, so we add a plain "Asthma" concept below
    "M17.9": "239873007",  # knee osteoarthritis
    "R73.9": "15777000",   # prediabetes (official map: inexact, R73.9 says less)
    "Z34.9": "72892002",   # normal pregnancy
    # Codes with NO entry here have no standard concept to point to, so they get id 0:
    #   F32.0, G43.0, I48, K21.9, M54.5 -> not among the 14 SNOMED concepts we were given
    #   H66.9, J01.9                    -> their SNOMED codes are left out of Week 6 on purpose
}
# Those last two, listed so the explanation in the map can say why.
WITHHELD_ON_PURPOSE = {"H66.9", "J01.9"}

# Our Lab 3 words for "how close is the match" -> the words the project brief uses.
MATCH = {"equivalent": "exact", "wider": "broader", "narrower": "narrower",
         "inexact": "inexact", "unmatched": "unmapped"}


def norm(text):
    """Tidy a term so two spellings compare equal: collapse spaces, ignore capitals."""
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def read(path):
    """Read a CSV file into a list of dictionaries (one per row)."""
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main():
    OUT_V.mkdir(parents=True, exist_ok=True)
    OUT_M.mkdir(parents=True, exist_ok=True)

    # ---- 1. Load the inputs and check they line up -----------------------------
    cmap = read(CONCEPT_MAP)                  # our Lab 3 map, 651 rows
    pl = read(LAB3 / "data" / "problem_list.csv")          # hospital B, 651 rows
    assert len(cmap) == len(pl) == 651
    # concept_map.csv has no patient column, so we rely on both files having the same row
    # order. This check proves that: every line must have the same term and local code.
    for m, p in zip(cmap, pl):
        assert m["source_term"] == norm(p["local_term"]) and m["source_code"] == p["local_code"]

    # The standard SNOMED concepts that already exist in Week 6, found by their SNOMED code.
    snomed = {r["concept_code"]: r for r in read(W6 / "concept.csv") if r["vocabulary_id"] == "SNOMED"}
    existing_ids = {int(r["concept_id"]) for r in read(W6 / "concept.csv")}
    titles = {r["code"]: r["title"] for r in read(LAB3 / "vocab" / "icd10_subset.csv")}

    # ---- 2. Give every ICD-10 code we use its own new concept id ----------------
    used = sorted({m["target_code"] for m in cmap if m["target_code"]})   # the 18 codes B ends up on
    icd_id = {code: ICD_BASE + i + 1 for i, code in enumerate(used)}      # 2,100,000,001, ...
    assert not (set(icd_id.values()) | {ASTHMA_ID}) & existing_ids, "concept id collision"

    def standard_id(icd_code):
        """The standard concept id this ICD-10 code points to, or 0 if there is none."""
        code = ICD_TO_SNOMED.get(icd_code)
        if code is None:
            return 0
        if code == "195967001":              # our added Asthma concept
            return ASTHMA_ID
        return int(snomed[code]["concept_id"])

    # ---- 3. Write the new rows for the vocabulary ------------------------------
    concept_cols = ["concept_id", "concept_name", "domain_id", "vocabulary_id", "concept_class_id",
                    "standard_concept", "concept_code", "valid_start_date", "valid_end_date",
                    "invalid_reason"]
    with open(OUT_V / "concept.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(concept_cols)
        for code in used:
            # ICD-10 concepts are "source" concepts: standard_concept is left empty on purpose.
            w.writerow([icd_id[code], titles[code], "Condition", "ICD10", "ICD10 Code",
                        "", code, START, END, ""])
        # The one STANDARD concept we add: Asthma, the parent of Childhood asthma.
        w.writerow([ASTHMA_ID, "Asthma", "Condition", "SNOMED", "Clinical Finding", "S",
                    "195967001", START, END, ""])

    # "Maps to" rows: they tell the ETL which standard concept an ICD-10 concept stands for.
    with open(OUT_V / "concept_relationship.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["concept_id_1", "concept_id_2", "relationship_id",
                    "valid_start_date", "valid_end_date", "invalid_reason"])
        w.writerow([ASTHMA_ID, ASTHMA_ID, "Maps to", START, END, ""])   # a standard concept maps to itself
        for code in used:
            if standard_id(code):            # no row at all when there is no standard concept
                w.writerow([icd_id[code], standard_id(code), "Maps to", START, END, ""])

    # Ancestor rows: Asthma sits above Childhood asthma (and is its own ancestor at distance 0).
    with open(OUT_V / "concept_ancestor.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ancestor_concept_id", "descendant_concept_id",
                    "min_levels_of_separation", "max_levels_of_separation"])
        childhood_asthma = int(snomed["233678006"]["concept_id"])
        w.writerow([ASTHMA_ID, ASTHMA_ID, 0, 0])
        w.writerow([ASTHMA_ID, childhood_asthma, 1, 1])

    # ---- 4. Build source_to_concept_map: one row per local code + term ---------
    groups = defaultdict(list)
    for m, p in zip(cmap, pl):
        groups[(m["source_code"], m["source_term"])].append((m, p))

    out_cols = ["source_code", "source_vocabulary_id", "source_term", "icd10_code", "icd10_concept_id",
                "target_concept_id", "target_vocabulary_id", "match_type", "equivalence",
                "standard_concept_found", "unmapped_reason", "reason", "rows", "patients",
                "valid_start_date", "valid_end_date", "invalid_reason"]
    out_rows = []
    # Biggest groups first, so the map reads from the most common term downwards.
    for (code, term), items in sorted(groups.items(), key=lambda kv: (-len(kv[1]), kv[0][1])):
        m = items[0][0]                      # every row in the group has the same mapping
        icd = m["target_code"]
        std = standard_id(icd) if icd else 0
        reason = m["reason"]
        if icd and not std:
            why = ("its SNOMED code is left out of the vocabulary on purpose, as at hospital A"
                   if icd in WITHHELD_ON_PURPOSE else "the shipped SNOMED subset has no concept for it")
            reason += f" [No standard concept: {why}, so concept_id 0.]"
        out_rows.append({
            # Rows with no local code are identified by their text instead.
            "source_code": code or term,
            "source_vocabulary_id": "HOSPB_LOCAL" if code else "HOSPB_TEXT",
            "source_term": term,
            "icd10_code": icd,
            "icd10_concept_id": icd_id.get(icd, 0),
            "target_concept_id": std,
            "target_vocabulary_id": "SNOMED" if std else "",
            "match_type": MATCH[m["equivalence"]],
            "equivalence": m["equivalence"],
            "standard_concept_found": "yes" if std else "no",
            "unmapped_reason": m["unmapped_reason"],
            "reason": reason,
            "rows": len(items),
            "patients": len({p["patient_ref"] for _, p in items}),   # patients, not rows
            "valid_start_date": START, "valid_end_date": END, "invalid_reason": "",
        })
    with open(OUT_M / "source_to_concept_map.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=out_cols)
        w.writeheader()
        w.writerows(out_rows)

    # ---- 5. Print the numbers for the report -----------------------------------
    total_rows = sum(r["rows"] for r in out_rows)
    all_patients = len({p["patient_ref"] for p in pl})

    def rows(test):
        return sum(r["rows"] for r in out_rows if test(r))

    def patients(test):
        """Distinct patients with at least one row in the groups that pass the test."""
        keys = {(r["source_code"], r["source_term"]) for r in out_rows if test(r)}
        return len({p["patient_ref"] for m, p in zip(cmap, pl)
                    if ((m["source_code"] or m["source_term"]), m["source_term"]) in keys})

    has_icd = lambda r: r["icd10_code"] != ""
    has_std = lambda r: r["target_concept_id"] != 0
    print(f"terms/code groups : {len(out_rows)}   rows {total_rows}   patients {all_patients}")
    print(f"ICD-10 concepts   : {len(used)} minted ({ICD_BASE + 1}..{ICD_BASE + len(used)}), plus Asthma {ASTHMA_ID}")
    for label, test in (("mapped to an ICD-10 code", has_icd),
                        ("reach a standard concept", has_std),
                        ("no ICD-10 code", lambda r: not has_icd(r)),
                        ("ICD-10 but concept_id 0", lambda r: has_icd(r) and not has_std(r))):
        print(f"{label:26}: {rows(test):4d} rows ({100 * rows(test) / total_rows:4.1f}%)  "
              f"{patients(test):4d} patients")
    for kind in ("exact", "broader", "narrower", "inexact", "unmapped"):
        print(f"  match_type {kind:9}: {rows(lambda r: r['match_type'] == kind):4d} rows")


if __name__ == "__main__":
    main()
