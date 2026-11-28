#!/usr/bin/env python3
"""HY-489 Track 1: load hospital B's problem list into the same CDM as hospital A.

    # 1. hospital A first (course code, unchanged or with the extension patch)
    python lectures/week06/etl.py
    # 2. then B, into the same database
    python etl/etl_b.py

    # B alone, so characterise.py can profile the site by itself
    python etl/etl_b.py --standalone --db build/cdm_b.db

    # sensitivity runs, each on a COPY of the database
    python etl/etl_b.py --out build/sens_window.db --op-mode window
    python etl/etl_b.py --out build/sens_noroute.db --no-domain-routing
    python etl/etl_b.py --out build/sens_exact.db  --exact-only
    python etl/etl_b.py --out build/sens_icd.db    --prefer-source-icd10

Re-running is safe: B's rows are deleted and reloaded, A's rows are never touched.
The six ETL decisions for B are marked DECISION below and written up in
etl/DECISIONS.md. Course code in lectures/week06 is imported, never edited.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import re
import shutil
import sqlite3
import sys
from collections import Counter
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
WEEK06 = REPO / "lectures" / "week06"
PROBLEM_LIST = REPO / "labs" / "lab03" / "data" / "problem_list.csv"
EXT_DIR = REPO / "vocab" / "extensions"
DEFAULT_DB = WEEK06 / "cdm.db"

if not (WEEK06 / "etl.py").exists():
    sys.exit("Cannot find lectures/week06/etl.py. Clone the whole repository.")
_spec = importlib.util.spec_from_file_location("week06_etl", WEEK06 / "etl.py")
week6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(week6)          # course code, reused as it stands

# ------------------------------------------------------------------ constants

# Id ranges. A's person_id is a 48-bit hash (< 2.9e14). B's is 10**15 plus a
# 40-bit hash, so the two ranges are disjoint by construction.
B_PERSON_BASE = 10 ** 15
# A's clinical row ids are small counters (1..N, and 10,000,001+ for observations).
# B's are 100,000,000 + the number in row_id, so a B row can be traced by its id.
B_ROW_BASE = 100_000_000

CARE_SITE_A, CARE_SITE_B = 1, 2

# Setting of the entry (recorded_by), stored as a type concept. Ids from
# 2,200,000,000 so they cannot collide with the Week 6 vocabulary (2,000,000,xxx)
# or the ICD-10 extension (2,100,000,xxx).
SETTING_IDS = {
    "clinic": 2_200_000_001,
    "letter": 2_200_000_002,
    "ed":     2_200_000_003,
    "ward":   2_200_000_004,
}
SETTING_UNKNOWN = 2_200_000_099
SETTING_CONCEPTS = [(cid, "B entry recorded in: " + key, key) for key, cid in SETTING_IDS.items()]
SETTING_CONCEPTS.append((SETTING_UNKNOWN, "B entry recorded in: unknown setting", "unknown"))

# DECISION 1 (unknown demographics). The schema says year_of_birth NOT NULL and
# B has none. 0 is not a year anyone was born in, so it can never be mistaken
# for data. Never use a plausible value. Anything that computes age must
# filter year_of_birth > 0.
UNKNOWN_YEAR_OF_BIRTH = 0

WINDOW = ("2024-01-01", "2025-12-31")
DATE_RE = re.compile(r"\d{4}-\d{2}-\d{2}")


# ------------------------------------------------------------------ utilities

def normalise(text: str) -> str:
    """The mapping file's key normalisation. Must stay identical to Member A's."""
    return re.sub(r"\s+", " ", text or "").strip().casefold()


def b_person_id(patient_ref: str) -> int:
    digest = hashlib.sha256(("B:" + patient_ref).encode("utf-8")).hexdigest()
    return B_PERSON_BASE + int(digest[:10], 16)          # 40 bits


def b_op_id(patient_ref: str) -> int:
    digest = hashlib.sha256(("B-op:" + patient_ref).encode("utf-8")).hexdigest()
    return B_PERSON_BASE + int(digest[:10], 16)


def row_number(row_id: str) -> int:
    m = re.fullmatch(r"PL-(\d+)", (row_id or "").strip())
    if not m:
        sys.exit("row_id %r does not look like PL-0123" % row_id)
    return int(m.group(1))


def read_problem_list(path: Path):
    if not path.exists():
        sys.exit("Cannot find %s" % path)
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def find_map(explicit):
    if explicit:
        return Path(explicit)
    hits = sorted(REPO.glob("vocab/**/source_to_concept_map.csv"))
    if not hits:
        sys.exit("No source_to_concept_map.csv under vocab/. Pass --map PATH.")
    if len(hits) > 1:
        print("Several source_to_concept_map.csv found, using %s" % hits[0])
    return hits[0]


def load_map(path: Path):
    """Index the mapping by (source_code, normalised term)."""
    index = {}
    with open(path, newline="", encoding="utf-8-sig") as fh:
        for m in csv.DictReader(fh):
            term = normalise(m["source_term"])
            code = m["source_code"].strip()
            for key in {(code, term), (normalise(code), term)}:
                old = index.get(key)
                if old and (old["target_concept_id"], old["icd10_concept_id"]) != (
                        m["target_concept_id"], m["icd10_concept_id"]):
                    sys.exit("The mapping file gives two different answers for %r" % (key,))
                index[key] = m
    return index


def lookup(index, local_code, local_term):
    term = normalise(local_term)
    code = (local_code or "").strip()
    # a row with a local code is looked up by that code; a free-text row by its term
    return index.get((code, term)) if code else index.get((term, term))


# ------------------------------------------------------------------- database

def build_standalone(path: Path):
    """A fresh CDM holding only the vocabulary, for profiling B by itself."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    con.executescript(Path(week6.SCHEMA).read_text(encoding="utf-8"))
    vocab = week6.Vocabulary()
    con.executemany(
        "INSERT INTO concept VALUES (?,?,?,?,?,?,?,?,?,?)",
        [(r["concept_id"], r["concept_name"], r["domain_id"], r["vocabulary_id"],
          r["concept_class_id"], r["standard_concept"] or None, r["concept_code"],
          r["valid_start_date"], r["valid_end_date"], r["invalid_reason"] or None)
         for r in vocab.concepts.values()])
    con.executemany(
        "INSERT INTO concept_relationship VALUES (?,?,?,?,?,?)",
        [(int(r["concept_id_1"]), int(r["concept_id_2"]), r["relationship_id"],
          r["valid_start_date"], r["valid_end_date"], r["invalid_reason"] or None)
         for r in week6.read_vocab("concept_relationship.csv")])
    con.executemany(
        "INSERT INTO concept_ancestor VALUES (?,?,?,?)",
        [(int(r["ancestor_concept_id"]), int(r["descendant_concept_id"]),
          int(r["min_levels_of_separation"]), int(r["max_levels_of_separation"]))
         for r in week6.read_vocab("concept_ancestor.csv")])
    con.commit()
    return con


def purge_b(con):
    """Make re-runs safe: remove only what an earlier B load wrote."""
    for table in ("person", "observation_period", "condition_occurrence", "observation"):
        con.execute("DELETE FROM %s WHERE person_id >= ?" % table, (B_PERSON_BASE,))


def add_site_support(con):
    """The Week 6 schema has no care_site. Add it, and person.care_site_id."""
    con.execute("""CREATE TABLE IF NOT EXISTS care_site (
        care_site_id                INTEGER PRIMARY KEY,
        care_site_name              TEXT,
        place_of_service_concept_id INTEGER,
        location_id                 INTEGER,
        care_site_source_value      TEXT,
        place_of_service_source_value TEXT)""")
    cols = [r[1] for r in con.execute("PRAGMA table_info(person)")]
    if "care_site_id" not in cols:
        con.execute("ALTER TABLE person ADD COLUMN care_site_id INTEGER")
    con.executemany(
        "INSERT OR REPLACE INTO care_site VALUES (?,?,?,?,?,?)",
        [(CARE_SITE_A, "Hospital A", 0, None, "HOSP-A", "hospital"),
         (CARE_SITE_B, "Hospital B", 0, None, "HOSP-B", "hospital")])
    con.execute("UPDATE person SET care_site_id = ? WHERE person_id < ? AND care_site_id IS NULL",
                (CARE_SITE_A, B_PERSON_BASE))


def add_setting_concepts(con):
    con.executemany(
        "INSERT OR IGNORE INTO concept VALUES (?,?,?,?,?,?,?,?,?,?)",
        [(cid, name, "Type Concept", "Type Concept", "Condition Type", "S",
          "HY489 B setting: " + code, "1970-01-01", "2099-12-31", None)
         for cid, name, code in SETTING_CONCEPTS])


def load_extensions(con):
    """Add vocab/extensions/*/ rows (ICD-10 etc.) that the database does not have yet.

    Idempotent: harmless if the extension patch already loaded them with hospital A.
    """
    known_c = {r[0] for r in con.execute("SELECT concept_id FROM concept")}
    known_r = set(con.execute(
        "SELECT concept_id_1, concept_id_2, relationship_id FROM concept_relationship"))
    known_a = set(con.execute(
        "SELECT ancestor_concept_id, descendant_concept_id FROM concept_ancestor"))
    added = Counter()
    if not EXT_DIR.exists():
        return added
    for folder in sorted(p for p in EXT_DIR.iterdir() if p.is_dir()):
        path = folder / "concept.csv"
        if path.exists():
            for r in _rows(path):
                cid = int(r["concept_id"])
                if cid in known_c:
                    continue
                con.execute("INSERT INTO concept VALUES (?,?,?,?,?,?,?,?,?,?)",
                            (cid, r["concept_name"], r["domain_id"], r["vocabulary_id"],
                             r["concept_class_id"], r["standard_concept"] or None,
                             r["concept_code"], r["valid_start_date"], r["valid_end_date"],
                             r["invalid_reason"] or None))
                known_c.add(cid)
                added["concept"] += 1
        path = folder / "concept_relationship.csv"
        if path.exists():
            for r in _rows(path):
                key = (int(r["concept_id_1"]), int(r["concept_id_2"]), r["relationship_id"])
                if key in known_r:
                    continue
                con.execute("INSERT INTO concept_relationship VALUES (?,?,?,?,?,?)",
                            (*key, r["valid_start_date"], r["valid_end_date"],
                             r["invalid_reason"] or None))
                known_r.add(key)
                added["concept_relationship"] += 1
        path = folder / "concept_ancestor.csv"
        if path.exists():
            for r in _rows(path):
                key = (int(r["ancestor_concept_id"]), int(r["descendant_concept_id"]))
                if key in known_a:
                    continue
                con.execute("INSERT INTO concept_ancestor VALUES (?,?,?,?)",
                            (*key, int(r["min_levels_of_separation"]),
                             int(r["max_levels_of_separation"])))
                known_a.add(key)
                added["concept_ancestor"] += 1
    return added


def _rows(path: Path):
    with open(path, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


# ------------------------------------------------------------------- the load

def run(con, args):
    purge_b(con)
    add_site_support(con)
    ext_added = load_extensions(con)
    add_setting_concepts(con)

    domain = dict(con.execute("SELECT concept_id, domain_id FROM concept"))
    row = con.execute(
        "SELECT concept_id FROM concept WHERE vocabulary_id='Type Concept' "
        "AND concept_code='EHR problem list entry'").fetchone()
    if row is None:
        sys.exit("Type concept 'EHR problem list entry' is missing from the vocabulary.")
    t_problem = row[0]

    icd_by_code, icd_maps = {}, {}
    if args.prefer_source_icd10:
        icd_by_code = {code.upper(): cid for cid, code in con.execute(
            "SELECT concept_id, concept_code FROM concept WHERE vocabulary_id = 'ICD10'")}
        icd_maps = dict(con.execute(
            "SELECT concept_id_1, concept_id_2 FROM concept_relationship "
            "WHERE relationship_id = 'Maps to' AND invalid_reason IS NULL"))

    src_rows = read_problem_list(Path(args.problem_list))
    map_path = find_map(args.map)
    index = load_map(map_path)

    persons, owner, spans = {}, {}, {}
    cond_rows, obs_rows = [], []
    count, skipped = Counter(), Counter()
    misses, tail, unknown_setting = Counter(), Counter(), Counter()
    by_setting, by_match = Counter(), Counter()
    seen_ids = set()

    for r in src_rows:
        count["rows in"] += 1
        ref = (r.get("patient_ref") or "").strip()
        when = week6.date_only(r.get("recorded_date") or "")
        if not ref:
            skipped["no patient_ref"] += 1
            continue
        if not DATE_RE.fullmatch(when):
            skipped["recorded_date is not a date"] += 1
            continue
        rid = B_ROW_BASE + row_number(r["row_id"])
        if rid in seen_ids:
            sys.exit("Duplicate row_id %s" % r["row_id"])
        seen_ids.add(rid)

        pid = persons.get(ref)
        if pid is None:
            pid = b_person_id(ref)
            if pid in owner:
                sys.exit("Hash collision between %s and %s" % (owner[pid], ref))
            owner[pid] = ref
            persons[ref] = pid
        span = spans.setdefault(pid, [when, when])
        span[0], span[1] = min(span[0], when), max(span[1], when)

        code = (r.get("local_code") or "").strip()
        term = (r.get("local_term") or "").strip()
        src_value = code or term                      # what the source said
        m = lookup(index, code, term)
        if m is None:
            # A lookup MISS is different from a row mapped to 0: it means the
            # mapping file does not cover this row at all. Reported, and fatal.
            misses[(code, term)] += 1
            target = source_concept = 0
            match = "no map row"
        else:
            target = int(m["target_concept_id"] or 0)
            source_concept = int(m["icd10_concept_id"] or 0)
            match = m["match_type"]
            if args.exact_only and match != "exact":
                target = 0                            # sensitivity: exact matches only
        by_match[match] += 1
        icd = (r.get("icd10_source") or "").strip().upper()
        if args.prefer_source_icd10 and icd:
            icd_cid = icd_by_code.get(icd)
            if icd_cid:
                new_target = icd_maps.get(icd_cid, 0)     # 0 when that ICD-10 has no Maps to
                if new_target != target:
                    count["icd route changed the standard concept"] += 1
                target, source_concept = new_target, icd_cid
                count["icd route used"] += 1
            else:
                count["icd route: code not in vocabulary, local mapping kept"] += 1
        for cid in (target, source_concept):
            if cid and cid not in domain:
                sys.exit("Concept %s is not in the concept table. Is the ICD-10 "
                         "extension in vocab/extensions/ ?" % cid)
        if target == 0:
            tail[(src_value, match)] += 1

        key = (r.get("recorded_by") or "").strip().casefold()
        setting = SETTING_IDS.get(key)
        if setting is None:
            unknown_setting[key] += 1
            setting = SETTING_UNKNOWN
        by_setting[key or "(empty)"] += 1
        if not (WINDOW[0] <= when <= WINDOW[1]):
            count["outside 2024-2025"] += 1

        # Routing by the DOMAIN of the mapped concept, as hospital A does.
        to_observation = (not args.no_domain_routing) and domain.get(target) == "Observation"
        if to_observation:
            obs_rows.append((rid, pid, target, when, setting, None, None, None, None, None,
                             src_value, source_concept))
        else:
            cond_rows.append((rid, pid, target, when, None, setting, None,
                              src_value, source_concept))

    if misses and not args.allow_misses:
        con.rollback()
        print("\nLOAD STOPPED: %d row(s) have no row in the mapping file:" % sum(misses.values()))
        for (code, term), n in misses.most_common(20):
            print("  %-12s %-40s %4d" % (code or "(no code)", term[:40], n))
        print("Fix the mapping file or pass --allow-misses.")
        sys.exit(1)

    # ---- person, observation_period, care_site link
    con.executemany(
        "INSERT INTO person (person_id, gender_concept_id, year_of_birth, month_of_birth, "
        "day_of_birth, race_concept_id, ethnicity_concept_id, person_source_value, "
        "gender_source_value, care_site_id) VALUES (?,?,?,?,?,?,?,?,?,?)",
        [(pid, 0, UNKNOWN_YEAR_OF_BIRTH, None, None, 0, 0, ref, None, CARE_SITE_B)
         for ref, pid in sorted(persons.items(), key=lambda kv: kv[1])])

    # DECISION 2 (what counts as observed).
    op_rows = []
    for ref, pid in persons.items():
        start, end = spans[pid]
        if args.op_mode == "window":
            start, end = WINDOW
        op_rows.append((b_op_id(ref), pid, start, end, t_problem))
    con.executemany("INSERT INTO observation_period VALUES (?,?,?,?,?)", op_rows)

    con.executemany("INSERT INTO condition_occurrence VALUES (?,?,?,?,?,?,?,?,?)", cond_rows)
    con.executemany("INSERT INTO observation VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", obs_rows)

    loaded = len(cond_rows) + len(obs_rows)
    if loaded + sum(skipped.values()) != count["rows in"]:
        con.rollback()
        sys.exit("Row accounting failed: %d in, %d loaded, %d skipped"
                 % (count["rows in"], loaded, sum(skipped.values())))

    # ---- cdm_source describes this database, so it must say what is in it
    con.execute("DELETE FROM cdm_source")
    name = ("HY-489 hospital B problem list" if args.standalone
            else "HY-489 two-hospital CDM (A + B)")
    con.execute(
        "INSERT INTO cdm_source VALUES (?,?,?,?,?,?,?,?,?)",
        (name, "HY489-AB" if not args.standalone else "HY489-B", "CSD, University of Crete",
         "Synthetic data. Hospital A: Synthea-style cohort. Hospital B: problem list, "
         "no demographics. Not real patients.",
         "lectures/week06/etl.py + etl/etl_b.py", "2026-09-01", date.today().isoformat(),
         week6.CDM_VERSION, week6.VOCAB_VERSION))
    con.commit()

    report(count, skipped, by_setting, by_match, tail, unknown_setting, misses, ext_added,
           len(persons), len(cond_rows), len(obs_rows), map_path, args)


def report(count, skipped, by_setting, by_match, tail, unknown_setting, misses, ext_added,
           n_persons, n_cond, n_obs, map_path, args):
    zero = sum(tail.values())
    loaded = n_cond + n_obs
    print()
    print("LOAD REPORT, HOSPITAL B")
    print("=" * 74)
    print("mapping file                 %s" % map_path)
    print("source rows in               %6d" % count["rows in"])
    print("  -> condition_occurrence    %6d" % n_cond)
    print("  -> observation             %6d   (routed by concept domain%s)" % (
        n_obs, ", ROUTING OFF" if args.no_domain_routing else ""))
    print("persons                      %6d   (gender and year of birth unknown)" % n_persons)
    print("rows with concept_id 0       %6d   %5.1f%% of loaded  (KEPT, the unmapped tail)" % (
        zero, 100.0 * zero / loaded if loaded else 0.0))
    print("rows outside 2024-2025       %6d" % count["outside 2024-2025"])
    print("observation_period mode      %s%s" % (
        args.op_mode, "   exact-only mapping ON" if args.exact_only else ""))
    if args.prefer_source_icd10:
        print("ICD-10 ROUTE ON: used on %d rows, changed the standard concept on %d, "
              "code not in vocabulary on %d (local mapping kept)" % (
                  count["icd route used"], count["icd route changed the standard concept"],
                  count["icd route: code not in vocabulary, local mapping kept"]))
    if ext_added:
        print("extension rows added now     %s" % dict(ext_added))
    print()
    print("Rows by match type:   " + ", ".join("%s %d" % kv for kv in by_match.most_common()))
    print("Rows by setting:      " + ", ".join("%s %d" % kv for kv in by_setting.most_common()))
    if unknown_setting:
        print("!! unrecognised settings mapped to 'unknown': %s" % dict(unknown_setting))
    if skipped:
        print("Rows not loaded, and why:")
        for reason, n in skipped.most_common():
            print("  %-50s %5d" % (reason, n))
    if count["rows in"] != 651:
        print("!! expected 651 rows in problem_list.csv, found %d" % count["rows in"])
    if n_persons != 458:
        print("!! expected 458 patients, found %d" % n_persons)
    if tail:
        print()
        print("The unmapped tail, top 10 by source code (all KEPT with concept_id 0):")
        for (code, match), n in tail.most_common(10):
            print("  %-28s %-10s %5d" % (code[:28], match, n))
    print()


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")      # Greek terms on a Windows console
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--db", default=str(DEFAULT_DB),
                    help="database to load B into (default: lectures/week06/cdm.db)")
    ap.add_argument("--out", help="copy --db here first and load into the copy")
    ap.add_argument("--standalone", action="store_true",
                    help="build a fresh CDM holding only B (writes to --db, or --out)")
    ap.add_argument("--map", help="path to source_to_concept_map.csv (default: search vocab/)")
    ap.add_argument("--problem-list", default=str(PROBLEM_LIST))
    ap.add_argument("--op-mode", choices=("span", "window"), default="span",
                    help="observation_period: first-to-last entry (default) or 2024-2025 for all")
    ap.add_argument("--no-domain-routing", action="store_true",
                    help="sensitivity: put every row in condition_occurrence")
    ap.add_argument("--exact-only", action="store_true",
                    help="sensitivity: treat non-exact mappings as unmapped (concept_id 0)")
    ap.add_argument("--prefer-source-icd10", action="store_true",
                    help="sensitivity: when a row carries its own ICD-10 code, take the "
                         "standard concept from that code instead of from the local-code mapping")
    ap.add_argument("--allow-misses", action="store_true",
                    help="load rows the mapping file does not cover, as concept_id 0")
    args = ap.parse_args()

    target = Path(args.out or args.db)
    if args.standalone:
        con = build_standalone(target)
    else:
        src = Path(args.db)
        if not src.exists():
            sys.exit("%s does not exist. Run lectures/week06/etl.py first (hospital A)." % src)
        if args.out:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, target)
        con = sqlite3.connect(target)
    print("Loading hospital B into %s" % target)
    run(con, args)
    con.close()


if __name__ == "__main__":
    main()
