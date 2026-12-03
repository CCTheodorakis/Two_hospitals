"""Member A: the mapping report for hospital B (numbers, not opinions).

WHAT THIS SCRIPT ANSWERS
------------------------
1. How many of B's rows (and patients) end up with a real standard concept, and how many
   end with concept_id 0?  Where does the unmapped tail come from?          (WP1, bullet 4)
2. Which different source terms get squashed into the same code (the "collapses")?
3. A preview of the question for B only (type 2 diabetes, hypertension), exact-only against
   every match.
4. Do the sending system's 210 pre-filled ICD-10 codes agree with our own mapping?
                                                                            (going further)

RULES WE FOLLOW (from the project brief)
  * Rows with concept_id 0 are NEVER dropped. They are counted and reported.
  * Patients are counted separately from rows. One patient can have many rows, and the same
    patient can appear in several groups below, so patient counts must NOT be added up.
  * Nothing here changes any input file. It only reads, then writes into project/mapping/report/.

INPUTS
  project/vocab/source_to_concept_map.csv     our map (built by build_member_a.py)
  labs/lab03/data/problem_list.csv            hospital B
  labs/lab03/concept_map.csv                  the team's Lab 3 map (row i = problem_list row i)
  lectures/week06/vocab/concept.csv           to look up each concept's domain
  labs/lab03/src/mapping.py                   used only for the independent check in section 4

HOW TO RUN (from anywhere):  python project/mapping/mapping_report.py
Running it twice gives the same files. Run check_report.py afterwards to double-check the numbers.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

# All paths come from paths.py, so these scripts run in the course repo and in the team repo.
from paths import CONCEPT_MAP, LAB3, MAP, REPORT as OUT, ROOT, VEXT, W6

# COPD cannot be measured because the supplied vocabulary has no target concept.
T2D = 201826        # Type 2 diabetes mellitus
HTN_STRICT = 320128  # Essential hypertension
HTN_BROAD = 316866   # Hypertensive disorder (the parent). B never maps to it, see section 3.
WINDOW = ("2024-01-01", "2025-12-31")   # the period B covers, from PLAN.md


def norm(text):
    """Same tidy-up as the rest of the project: collapse spaces, ignore capitals."""
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def read(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write_csv(name, columns, rows):
    """Write one result table. rows is a list of dicts."""
    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / name, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)


def md_table(columns, rows):
    """A small markdown table, so the report text is generated from the numbers (no retyping)."""
    lines = ["| " + " | ".join(columns) + " |", "|" + "---|" * len(columns)]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]) for c in columns) + " |")
    return "\n".join(lines)


def main():
    # ------------------------------------------------------------------
    # 0. Load everything and make one record per row of hospital B.
    # ------------------------------------------------------------------
    pl = read(LAB3 / "data" / "problem_list.csv")
    cmap = read(CONCEPT_MAP)
    s2c = {(r["source_code"], r["source_term"]): r for r in read(MAP)}
    assert len(pl) == len(cmap) == 651, "B should have 651 rows"

    # Domain of every concept: tells us which CDM table a row would land in.
    domain = {int(r["concept_id"]): r["domain_id"] for r in read(W6 / "concept.csv")}
    for r in read(VEXT / "concept.csv"):
        domain[int(r["concept_id"])] = r["domain_id"]
    names = {int(r["concept_id"]): r["concept_name"] for r in read(W6 / "concept.csv")}
    for r in read(VEXT / "concept.csv"):
        names[int(r["concept_id"])] = r["concept_name"]

    recs = []
    for p, m in zip(pl, cmap):
        # concept_map.csv has no patient column, so rows are matched by position. Prove it:
        assert m["source_term"] == norm(p["local_term"]) and m["source_code"] == p["local_code"]
        # Every row of B must be inside the analysis window (otherwise the window rule bites).
        assert WINDOW[0] <= p["recorded_date"] <= WINDOW[1], p["row_id"]
        key = (m["source_code"] or m["source_term"], m["source_term"])   # same key as the map
        s = s2c[key]                                                      # KeyError = map is missing a term
        std = int(s["target_concept_id"])
        recs.append({
            "patient": p["patient_ref"], "term": m["source_term"], "icd": m["target_code"],
            "std": std, "match": s["match_type"], "why_unmapped": m["unmapped_reason"],
            "preset": p["icd10_source"], "setting": p["recorded_by"],
            # Where the row would go if B's ETL routes by domain like the Week 6 ETL does.
            "table": ("condition_occurrence" if std == 0
                      else "observation" if domain[std] == "Observation" else "condition_occurrence"),
        })
    N_ROWS = len(recs)
    ALL_PATIENTS = {r["patient"] for r in recs}
    N_PAT = len(ALL_PATIENTS)

    def count(rs):
        """(rows, distinct patients) for a list of records."""
        return len(rs), len({r["patient"] for r in rs})

    def pct(n):
        return f"{100 * n / N_ROWS:.1f}%"

    md = []   # the markdown report is built up here
    md.append(f"# Mapping report: hospital B ({N_ROWS} rows, {N_PAT} patients)\n")
    md.append("Rows and patients are counted separately. A patient can be in several groups, so "
              "**patient counts must not be added together.** Rows with `concept_id 0` are kept and "
              "counted everywhere.\n")

    # ------------------------------------------------------------------
    # 1. Where does each row end up? (every row is in exactly one stage)
    # ------------------------------------------------------------------
    stages = [
        ("A. Standard concept, goes to condition_occurrence",
         lambda r: r["std"] != 0 and r["table"] == "condition_occurrence"),
        ("B. Standard concept, goes to observation (prediabetes, pregnancy, obesity)",
         lambda r: r["std"] != 0 and r["table"] == "observation"),
        ("C. ICD-10 code found, but concept_id 0 (no standard concept exists)",
         lambda r: r["std"] == 0 and r["icd"] != ""),
        ("D. No ICD-10 code at all, concept_id 0",
         lambda r: r["std"] == 0 and r["icd"] == ""),
    ]
    stage_rows, covered = [], 0
    for label, test in stages:
        sel = [r for r in recs if test(r)]
        n, pt = count(sel)
        covered += n
        stage_rows.append({"stage": label, "rows": n, "pct_of_rows": pct(n), "patients": pt})
    assert covered == N_ROWS, "every row must be in exactly one stage"   # the stages partition B
    zero = [r for r in recs if r["std"] == 0]
    n0, p0 = count(zero)
    stage_rows.append({"stage": "concept_id 0 in total (C + D)", "rows": n0,
                       "pct_of_rows": pct(n0), "patients": p0})
    write_csv("stages.csv", ["stage", "rows", "pct_of_rows", "patients"], stage_rows)

    # Patients that lose everything: no row of theirs reaches a standard concept.
    by_patient = defaultdict(list)
    for r in recs:
        by_patient[r["patient"]].append(r)
    only_zero = [p for p, rs in by_patient.items() if all(r["std"] == 0 for r in rs)]
    only_obs = [p for p, rs in by_patient.items() if all(r["table"] == "observation" for r in rs)]
    md.append("## 1. Where the rows end up\n")
    md.append(md_table(["stage", "rows", "pct_of_rows", "patients"], stage_rows) + "\n")
    md.append(f"- **{len(only_zero)} patients** have *every* row on concept_id 0, so they contribute "
              f"nothing to any count by concept (but stay in the denominator).")
    md.append(f"- **{len(only_obs)} patients** have only observation-domain rows. If B's ETL routes by "
              f"domain like Week 6, they would have no `condition_occurrence` row, and a denominator "
              f"built on `condition_occurrence` would miss them. Kitsos should decide this on purpose.\n")

    # ------------------------------------------------------------------
    # 2. The unmapped tail, split by cause.
    # ------------------------------------------------------------------
    tail = []
    for reason in ("not_a_diagnosis", "too_vague", "negation", "free_text_other"):
        sel = [r for r in recs if r["icd"] == "" and r["why_unmapped"] == reason]
        n, pt = count(sel)
        tail.append({"group": f"no ICD-10: {reason}", "terms": len({r['term'] for r in sel}),
                     "rows": n, "pct_of_rows": pct(n), "patients": pt,
                     "examples": "; ".join(sorted({r["term"] for r in sel}))})
    assert sum(t["rows"] for t in tail) == stage_rows[3]["rows"], "tail must add up to stage D"
    gap_by_code = defaultdict(list)
    for r in recs:
        if r["std"] == 0 and r["icd"]:
            gap_by_code[r["icd"]].append(r)
    for code, sel in sorted(gap_by_code.items(), key=lambda kv: -len(kv[1])):
        n, pt = count(sel)
        tail.append({"group": f"ICD-10 {code}, no standard concept", "terms": len({r['term'] for r in sel}),
                     "rows": n, "pct_of_rows": pct(n), "patients": pt,
                     "examples": "; ".join(sorted({r["term"] for r in sel}))})
    write_csv("unmapped_tail.csv", ["group", "terms", "rows", "pct_of_rows", "patients", "examples"], tail)
    md.append("## 2. The unmapped tail\n")
    md.append(md_table(["group", "terms", "rows", "pct_of_rows", "patients", "examples"], tail) + "\n")
    md.append("The first four lines are rows with no ICD-10 code (stage D). The rest are rows that "
              "reached an ICD-10 code but have no standard concept to go to (stage C).\n")

    # ------------------------------------------------------------------
    # 3. Collapses: many different source terms on one code.
    # ------------------------------------------------------------------
    by_icd = defaultdict(list)
    for r in recs:
        if r["icd"]:
            by_icd[r["icd"]].append(r)
    collapse = []
    for code, sel in by_icd.items():
        n, pt = count(sel)
        terms = sorted({r["term"] for r in sel})
        lossy = sorted({r["match"] for r in sel} - {"exact"})
        std = {r["std"] for r in sel}.pop()      # one ICD-10 code has one standard concept
        collapse.append({"icd10_code": code, "standard_concept": names.get(std, "none (concept_id 0)"),
                         "distinct_terms": len(terms), "rows": n, "patients": pt,
                         "not_exact_matches": ", ".join(lossy) or "-", "terms": "; ".join(terms)})
    collapse.sort(key=lambda d: (-d["distinct_terms"], -d["rows"]))
    write_csv("collapse.csv", ["icd10_code", "standard_concept", "distinct_terms", "rows", "patients",
                               "not_exact_matches", "terms"], collapse)
    mapped_terms = {r["term"] for r in recs if r["icd"]}
    md.append("## 3. Collapses (many source terms onto one code)\n")
    md.append(f"{len(mapped_terms)} distinct terms reached {len(by_icd)} ICD-10 codes "
              f"({len(mapped_terms) / len(by_icd):.2f} terms per code). The codes that swallow the "
              f"most terms, with the detail that is lost when a match is not exact:\n")
    md.append(md_table(["icd10_code", "standard_concept", "distinct_terms", "rows", "patients",
                        "not_exact_matches", "terms"], [c for c in collapse if c["distinct_terms"] > 1]) + "\n")
    n_std0_codes = len(gap_by_code)
    md.append(f"At CDM level there is a bigger collapse: **{n_std0_codes} different ICD-10 codes "
              f"({len({r['term'] for rs in gap_by_code.values() for r in rs})} terms) all end on concept_id 0**, "
              f"together with the {stage_rows[3]['rows']} rows that have no ICD-10 code at all. "
              f"After the ETL, a researcher cannot tell them apart without the source value.\n")

    # ------------------------------------------------------------------
    # 4. Preview of our question for B only (not the pooled answer; that is Declan's).
    # ------------------------------------------------------------------
    assert not [r for r in recs if r["std"] == HTN_BROAD], "B was expected to have no 316866 rows"
    preview = []
    for label, cid in (("Type 2 diabetes (201826)", T2D), ("Essential hypertension (320128)", HTN_STRICT)):
        every = [r for r in recs if r["std"] == cid]
        exact = [r for r in every if r["match"] == "exact"]
        ne, pe = count(exact)
        na, pa = count(every)
        preview.append({"condition": label,
                        "patients_exact_only": pe, "share_exact_only": f"{100 * pe / N_PAT:.1f}%",
                        "patients_all_matches": pa, "share_all_matches": f"{100 * pa / N_PAT:.1f}%",
                        "rows_all_matches": na,
                        "terms_not_exact": "; ".join(sorted({r["term"] for r in every if r["match"] != "exact"})) or "-"})
    preview.append({"condition": "COPD", "patients_exact_only": "not measurable",
                    "share_exact_only": "not measurable", "patients_all_matches": "not measurable",
                    "share_all_matches": "not measurable", "rows_all_matches": "not measurable",
                    "terms_not_exact": "target concept absent from supplied vocabulary; this is not evidence of zero cases"})
    write_csv("question_preview_B.csv",
              ["condition", "patients_exact_only", "share_exact_only", "patients_all_matches",
               "share_all_matches", "rows_all_matches", "terms_not_exact"], preview)
    md.append(f"## 4. Preview of the question at B (denominator: all {N_PAT} patients with any row)\n")
    md.append("This is only B, and only what the mapping allows. The pooled figure and the window "
              "restriction at A are Declan's work.\n")
    md.append(md_table(["condition", "patients_exact_only", "share_exact_only", "patients_all_matches",
                        "share_all_matches", "rows_all_matches", "terms_not_exact"], preview) + "\n")
    md.append("The COPD row is **not measurable**, not zero: the supplied vocabulary has no COPD target "
              "concept, so these data cannot support a COPD prevalence estimate.\n")
    md.append("- B has **no rows on 316866** (hypertensive disorder): its `htn` rows were mapped to essential "
              "hypertension. So at B the broad and the strict hypertension counts are identical by "
              "construction; they only differ at hospital A. Say this next to the numbers.\n")

    # ------------------------------------------------------------------
    # 5. The 210 rows that arrive with an ICD-10 code (going further).
    #    Independent check: we derive our own best code from the TERM ONLY (using the
    #    official map and the ICD-10 titles), then compare it with what the sending system wrote.
    # ------------------------------------------------------------------
    sys.path.insert(0, str(LAB3))
    from src.vocab import Vocab          # the lab's own vocabulary reader
    from src import mapping              # the team's mapping module
    vocab = Vocab()
    cat = lambda c: c.split(".")[0]      # J02.9 -> J02

    preset_rows = []
    by_term = defaultdict(list)
    for r in recs:
        if r["preset"]:
            by_term[(r["term"], r["preset"])].append(r)
    for (term, preset), sel in sorted(by_term.items(), key=lambda kv: -len(kv[1])):
        cands = mapping._derive(term, vocab)                       # our own evidence, preset not used
        derived = cands[0]["icd10_code"] if cands else ""
        final = sel[0]["icd"]
        if not derived:
            verdict = "no independent code"
        elif derived == preset:
            verdict = "agree, same code"
        elif cat(derived) == cat(preset):
            verdict = "agree at category level"
        else:
            verdict = "DISAGREE"
        n, pt = count(sel)
        preset_rows.append({"term": term, "preset_code": preset, "our_independent_code": derived or "-",
                            "final_code_in_map": final or "-", "verdict": verdict,
                            "rows": n, "patients": pt})
    assert sum(p["rows"] for p in preset_rows) == 210, "expected 210 preset rows"
    write_csv("preset_check.csv", ["term", "preset_code", "our_independent_code", "final_code_in_map",
                                   "verdict", "rows", "patients"], preset_rows)
    summary = defaultdict(lambda: [0, set()])
    for p in preset_rows:
        summary[p["verdict"]][0] += p["rows"]
    for r in recs:
        if r["preset"]:
            term_verdict = next(p["verdict"] for p in preset_rows
                                if p["term"] == r["term"] and p["preset_code"] == r["preset"])
            summary[term_verdict][1].add(r["patient"])
    sum_rows = [{"verdict": v, "rows": a, "pct_of_210": f"{100 * a / 210:.1f}%", "patients": len(ps)}
                for v, (a, ps) in sorted(summary.items(), key=lambda kv: -kv[1][0])]
    md.append("## 5. The sending system's 210 pre-filled ICD-10 codes against our own\n")
    md.append("Our independent code comes from the term alone (official map and ICD-10 titles); the "
              "preset is not used to find it. 'Category level' means the same 3-character code, for "
              "example the sender wrote J02 and we wrote J02.9 (J02 on its own is not in our subset).\n")
    md.append(md_table(["verdict", "rows", "pct_of_210", "patients"], sum_rows) + "\n")
    md.append(md_table(["term", "preset_code", "our_independent_code", "final_code_in_map", "verdict",
                        "rows", "patients"], preset_rows) + "\n")
    wrong = [p for p in preset_rows if p["verdict"] == "DISAGREE"]
    md.append("The disagreements are errors in the sender's codes (the term and the code name different "
              "conditions): " +
              "; ".join(f"**{p['term']}** was coded {p['preset_code']} but is {p['final_code_in_map']} "
                        f"({p['rows']} rows)" for p in wrong) +
              ". Trusting the preset would have counted prediabetes as type 2 diabetes.\n")
    (OUT / "mapping_report.md").write_text("\n".join(md), encoding="utf-8")

    # Short print so the run shows the main numbers without opening the files.
    print(f"rows {N_ROWS}  patients {N_PAT}")
    for s in stage_rows:
        print(f"  {s['stage'][:70]:70} {s['rows']:4d} rows {s['pct_of_rows']:>6}  {s['patients']:4d} patients")
    print(f"patients with every row on concept_id 0: {len(only_zero)};  observation-only patients: {len(only_obs)}")
    for p in preview:
        if isinstance(p["patients_exact_only"], int):
            print(f"  {p['condition'][:34]:34} exact-only {p['patients_exact_only']:3d} pts, all matches {p['patients_all_matches']:3d} pts")
        else:
            print(f"  {p['condition'][:34]:34} not measurable: {p['terms_not_exact']}")
    for s in sum_rows:
        print(f"  presets {s['verdict']:26} {s['rows']:4d} rows ({s['pct_of_210']})")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
