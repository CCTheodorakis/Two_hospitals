"""Member A: double-check the mapping report with a DIFFERENT method.

WHY THIS EXISTS
---------------
mapping_report.py and build_member_a.py produce our numbers. A bug in them would produce
wrong numbers that look fine. So this script recomputes the key figures a second way:

  * with pandas instead of the csv module,
  * straight from the raw problem list and the Lab 3 map,
  * using term lists and code lists that are written out BY HAND below (not read from
    our own files), so it shares no logic with the scripts it is checking.

It also checks that the three vocabulary files, the map and the report agree with each other.
Every check prints PASS or FAIL. Exit code 0 means everything passed.

HOW TO RUN:  python project/mapping/check_report.py     (run the two build scripts first)
"""
import sys
from pathlib import Path

import pandas as pd

# All paths come from paths.py, so these scripts run in the course repo and in the team repo.
from paths import CONCEPT_MAP, LAB3, MAP, REPORT as REP, ROOT, VEXT, W6

failures = []


def check(label, ok, detail=""):
    print(f"[{'PASS' if ok else 'FAIL'}] {label}" + ("" if ok else f"   -> {detail}"))
    if not ok:
        failures.append(label)


def load(path):
    # keep_default_na=False: an empty cell stays "" (pandas must not turn "" or "NA" into NaN)
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


# ---------------------------------------------------------------------------
# Facts written out by hand. They come from reading the vocabularies, not from our scripts.
# ---------------------------------------------------------------------------
# ICD-10 codes with NO standard concept in the shipped vocabulary (so concept_id 0):
NO_STANDARD = {"F32.0", "G43.0", "I48", "K21.9", "M54.5",     # not among the 14 SNOMED concepts
               "H66.9", "J01.9"}                              # withheld on purpose in Week 6
# ICD-10 codes whose standard concept is in the Observation domain (go to the observation table):
OBSERVATION = {"R73.9", "Z34.9", "E66.9"}                     # prediabetes, pregnancy, obesity BMI
# Terms that mean type 2 diabetes / essential hypertension, and which of them are exact matches.
T2D_EXACT = {"type 2 diabetes mellitus", "dm2", "diabetes mellitus type ii"}
T2D_OTHER = {"t2dm, diet controlled"}                         # 'wider': E11 cannot say diet controlled
HTN_EXACT = {"essential hypertension", "htn", "hypertension, essential", "essential htn"}
HTN_OTHER = {"υπέρταση", "yπέρταση"}                          # 'narrower': rescued Greek spellings
# The sender's pre-filled codes: term -> (preset, how it should compare with our own code)
PRESET_EXPECTED = {
    "essential hypertension": ("I10", "agree, same code"),
    "type 2 diabetes mellitus": ("E11", "agree, same code"),
    "atrial fibrillation": ("I48", "agree, same code"),
    "anaemia": ("D64", "agree at category level"),            # we hold D64.9; D64 is not in our subset
    "acute viral pharyngitis": ("J02", "agree at category level"),
    "chronic sinusitis": ("J01", "DISAGREE"),                 # J01 is acute sinusitis; this is J32.9
    "prediabetes": ("E11", "DISAGREE"),                       # prediabetes is not type 2 diabetes
}

pl = load(LAB3 / "data" / "problem_list.csv")
cm = load(CONCEPT_MAP)
check("problem list and Lab 3 map both have 651 rows", len(pl) == len(cm) == 651)
check("rows line up by position (same term and code on every row)",
      (cm["source_code"].values == pl["local_code"].values).all()
      and (cm["source_term"].values == pl["local_term"].str.split().str.join(" ").str.casefold().values).all())

df = pd.DataFrame({"patient": pl["patient_ref"], "term": cm["source_term"], "icd": cm["target_code"],
                   "preset": pl["icd10_source"], "match": cm["equivalence"]})
N_PAT = df["patient"].nunique()
check("458 distinct patients", N_PAT == 458, N_PAT)


def rp(mask):
    """(rows, patients) for the rows selected by a boolean mask."""
    sub = df[mask]
    return len(sub), sub["patient"].nunique()


# ---------------------------------------------------------------------------
# 1. The four stages, recomputed from the hand-written code lists.
# ---------------------------------------------------------------------------
stage_a = df["icd"].ne("") & ~df["icd"].isin(NO_STANDARD) & ~df["icd"].isin(OBSERVATION)
stage_b = df["icd"].isin(OBSERVATION)
stage_c = df["icd"].isin(NO_STANDARD)
stage_d = df["icd"].eq("")
check("the four stages cover every row exactly once",
      (stage_a.astype(int) + stage_b.astype(int) + stage_c.astype(int) + stage_d.astype(int) == 1).all())

stages = load(REP / "stages.csv")
for label_start, mask in (("A.", stage_a), ("B.", stage_b), ("C.", stage_c), ("D.", stage_d),
                          ("concept_id 0 in total", stage_c | stage_d)):
    row = stages[stages["stage"].str.startswith(label_start)].iloc[0]
    rows, pats = rp(mask)
    check(f"stage '{label_start}' rows and patients match the report",
          (int(row["rows"]), int(row["patients"])) == (rows, pats),
          f"report {row['rows']}/{row['patients']} vs recomputed {rows}/{pats}")

# ---------------------------------------------------------------------------
# 2. The question preview for B, from hand-written term lists.
# ---------------------------------------------------------------------------
prev = load(REP / "question_preview_B.csv").set_index("condition")
for name, exact_terms, other_terms in (("Type 2 diabetes (201826)", T2D_EXACT, T2D_OTHER),
                                       ("Essential hypertension (320128)", HTN_EXACT, HTN_OTHER)):
    _, pe = rp(df["term"].isin(exact_terms))
    _, pa = rp(df["term"].isin(exact_terms | other_terms))
    got = (int(prev.loc[name, "patients_exact_only"]), int(prev.loc[name, "patients_all_matches"]))
    check(f"{name}: patients (exact only, all matches) match the report", got == (pe, pa),
          f"report {got} vs recomputed {(pe, pa)}")
copd = prev.loc["COPD"]
check("COPD is not reported as zero without a target concept",
      all(str(copd[column]) == "not measurable" for column in
          ("patients_exact_only", "share_exact_only", "patients_all_matches",
           "share_all_matches", "rows_all_matches"))
      and "target concept absent" in str(copd["terms_not_exact"]),
      f"report row {copd.to_dict()}")
# The 'other' terms really are the non-exact ones in the Lab 3 map, and nothing else is on these concepts.
check("diabetes and hypertension 'other' terms are exactly the non-exact matches",
      set(df[df["term"].isin(T2D_EXACT | T2D_OTHER | HTN_EXACT | HTN_OTHER)
             & df["match"].ne("equivalent")]["term"]) == T2D_OTHER | HTN_OTHER)
check("prediabetes is not counted as type 2 diabetes (its preset E11 is wrong)",
      "prediabetes" not in T2D_EXACT | T2D_OTHER and set(df[df["term"] == "prediabetes"]["icd"]) == {"R73.9"})

# ---------------------------------------------------------------------------
# 3. The 210 preset codes.
# ---------------------------------------------------------------------------
have_preset = df["preset"].ne("")
check("210 rows carry a preset ICD-10 code", have_preset.sum() == 210, have_preset.sum())
check("the presets sit on exactly the 7 expected terms",
      set(df[have_preset]["term"]) == set(PRESET_EXPECTED))
pc = load(REP / "preset_check.csv").set_index("term")
for term, (preset, expected) in PRESET_EXPECTED.items():
    check(f"preset check for '{term}': {preset} -> {expected}",
          pc.loc[term, "preset_code"] == preset and pc.loc[term, "verdict"] == expected,
          f"report says {pc.loc[term, 'preset_code']} / {pc.loc[term, 'verdict']}")
bad_rows = sum(int(pc.loc[t, "rows"]) for t, (_, v) in PRESET_EXPECTED.items() if v == "DISAGREE")
check("39 preset rows disagree (21 chronic sinusitis + 18 prediabetes)", bad_rows == 39, bad_rows)

# ---------------------------------------------------------------------------
# 4. The vocabulary files, the map and the CDM concept table agree with each other.
# ---------------------------------------------------------------------------
cmap = load(MAP)
check("source_to_concept_map: no duplicate (code, term) keys",
      not cmap.duplicated(subset=["source_code", "source_term"]).any())
check("source_to_concept_map: rows add up to 651", cmap["rows"].astype(int).sum() == 651)
icd = load(VEXT / "concept.csv")
rel = load(VEXT / "concept_relationship.csv")
anc = load(VEXT / "concept_ancestor.csv")
w6 = load(W6 / "concept.csv")
new_ids = set(icd["concept_id"].astype(int))
old_ids = set(w6["concept_id"].astype(int))
check("our concept ids do not collide with Week 6", not (new_ids & old_ids))
check("our ICD-10 ids are in 2,100,000,000 to 2,199,999,999 (Kitsos uses 2,200,000,000 and up)",
      all(2_100_000_000 <= i < 2_200_000_000 for i in new_ids))
check("concept ids are unique", icd["concept_id"].is_unique)
check("ICD-10 concepts are non-standard (standard_concept empty); Asthma is standard",
      icd[icd["vocabulary_id"] == "ICD10"]["standard_concept"].eq("").all()
      and icd[icd["concept_name"] == "Asthma"]["standard_concept"].eq("S").all())
all_ids = new_ids | old_ids
check("every 'Maps to' target exists", rel["concept_id_2"].astype(int).isin(all_ids).all())
check("every 'Maps to' source is one of our new concepts", rel["concept_id_1"].astype(int).isin(new_ids).all())
check("every ancestor row points at existing concepts",
      anc["ancestor_concept_id"].astype(int).isin(all_ids).all()
      and anc["descendant_concept_id"].astype(int).isin(all_ids).all())
# Follow the chain for every ICD-10 row of the map: icd10_concept_id --Maps to--> target_concept_id.
maps_to = dict(zip(rel["concept_id_1"].astype(int), rel["concept_id_2"].astype(int)))
chain_ok, unmapped_ok = True, True
for _, r in cmap.iterrows():
    cid, target = int(r["icd10_concept_id"]), int(r["target_concept_id"])
    if cid == 0:
        unmapped_ok &= target == 0 and r["icd10_code"] == ""
    else:
        chain_ok &= maps_to.get(cid, 0) == target       # no 'Maps to' row means concept_id 0
check("map chain: ICD-10 concept -> Maps to -> target_concept_id agrees on all 44 rows", chain_ok)
check("rows with no ICD-10 code have target 0", unmapped_ok)
check("ICD-10 code in the map matches the concept's code",
      all(icd.set_index("concept_id").loc[r["icd10_concept_id"], "concept_code"] == r["icd10_code"]
          for _, r in cmap.iterrows() if r["icd10_concept_id"] != "0"))
check("no row of B was dropped: every term in the problem list is in the map",
      set(zip(cm["source_code"].where(cm["source_code"] != "", cm["source_term"]), cm["source_term"]))
      == set(zip(cmap["source_code"], cmap["source_term"])))
for must, std in (("I10", 320128), ("E11", 201826)):
    r = cmap[cmap["icd10_code"] == must].iloc[0]
    check(f"{must} reaches standard concept {std}", int(r["target_concept_id"]) == std)
check("the 7 codes with no standard concept all have target 0",
      set(cmap[cmap["target_concept_id"] == "0"]["icd10_code"]) - {""} == NO_STANDARD)

# ---------------------------------------------------------------------------
print()
print("ALL CHECKS PASSED" if not failures else f"{len(failures)} CHECK(S) FAILED: " + "; ".join(failures))
sys.exit(0 if not failures else 1)
