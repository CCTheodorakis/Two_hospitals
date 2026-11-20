"""THE GRADED PART. Four functions, all of them stubs.

Fill them in, run the notebook, and the rest of the lab follows. The marking
rubric is on the slides and in HANDOUT.md; 30 of the 100 marks are for the
honesty of what you write down when a decision is not clean.

Nothing here needs a network connection, a licence or a server. It needs you to
decide what a line of somebody else's text means, and to record why.

A rule worth reading twice before you start: a mapping is not a lookup table.
It is a series of clinical judgements, and the ones you cannot defend in a
sentence are the ones that will be wrong.
"""

from __future__ import annotations

import re

from .vocab import Vocab

# Reasons a row cannot be mapped. Use these exact strings: metrics.py groups on
# them and the marking sheet expects them.
REASONS = (
    "no_match",          # a real clinical concept, but nothing in our vocabulary fits
    "not_in_subset",     # a real concept that ICD-10 has and our shipped subset does not
    "not_a_diagnosis",   # administrative, procedural, or otherwise not a problem
    "negation",          # the row says the patient does NOT have something
    "too_vague",         # nobody could say what was meant
    "free_text_other",   # text this pipeline is not equipped to read
)

# FHIR R4 ConceptMap equivalence values, the ones Week 5 used. R5 renamed these
# to relationship codes; the course baseline is R4.
EQUIVALENCES = ("equivalent", "wider", "narrower", "inexact", "unmatched")

import csv
import functools
from pathlib import Path


def normalise(term: str) -> str:
    """Return a comparable form of a free-text term.

    Two things this deliberately does NOT do:
      * it doesntt repair look-alike letters
        because guesing which script somebody meant is a decision, not a clean-up
      * it doesnt use .lower(): casefold(), so 'ΧΩΡΙΣ' and 'χωρίς' copare equal.
    """
    return " ".join((term or "").split()).casefold()


_GREEK_HTN = "\u03c5\u03c0\u03ad\u03c1\u03c4\u03b1\u03c3\u03b7"             # υπέρταση (Greek upsilon)
_LATIN_Y_HTN = "y\u03c0\u03ad\u03c1\u03c4\u03b1\u03c3\u03b7"                # yπέρταση (Latin y, U+0079)

_T2DM_WHY = ("the official map would send it to E11.9 'without complications', "
             "which asserts something no clinician wrote; E11 says exactly "
             "'Type 2 diabetes mellitus', so nothing is invented")

DECISIONS = {
    #hypertension
    "hypertension, essential": ("I10", "equivalent",
        "The same two words as 'Essential hypertension' in a different order, so it takes "
        "that concept's official target I10 with nothing gained or lost."),
    "essential htn": ("I10", "equivalent",
        "'HTN' is a listed synonym of Essential hypertension (SNOMED 59621000) and 'essential' "
        "is spelled out, so it names that concept exactly and I10 loses nothing."),
    _GREEK_HTN: ("I10", "narrower",
        "Greek for 'hypertension', not 'essential hypertension': it matches the SNOMED parent "
        "'Hypertensive disorder', whose official map to I10 is narrower because I10 excludes "
        "secondary hypertension, which the source never ruled out. Mapped by a hand-written "
        "exception, since this pipeline cannot read Greek in general."),
    _LATIN_Y_HTN: ("I10", "narrower",
        "Greek for 'hypertension', typed with a Latin 'y' (U+0079) in place of a Greek upsilon, "
        "a sending-system locale fault that normalisation cannot repair; mapped by an explicit "
        "exception with the same target and the same 'narrower' caveat (I10 excludes secondary "
        "hypertension), and the fault should be reported back to the sending hospital."),

    #type 2 diabetes
    "type 2 diabetes mellitus": ("E11", "equivalent",
        "SNOMED 44054006, but " + _T2DM_WHY + "."),
    "diabetes mellitus type ii": ("E11", "equivalent",
        "'Type II' is the Roman-numeral spelling of Type 2 diabetes mellitus, so it takes the same "
        "target for the same reason: E11.9 would invent 'without complications'."),
    "dm2": ("E11", "equivalent",
        "'DM2' abbreviates diabetes mellitus type 2 (the hospital's own code ENDO-D2 says the "
        "same); mapped to E11, not E11.9, so no absence of complications is asserted."),
    "t2dm, diet controlled": ("E11", "wider",
        "T2DM is a listed synonym of Type 2 diabetes mellitus, so it goes to E11, but "
        "'diet controlled' has no place in ICD-10 and is lost."),

    #asthma
    "asthma": ("J45.9", "equivalent",
        "Plain 'asthma' with no type or severity matches J45.9 'Asthma, unspecified', both being "
        "unspecified; the parent concept Asthma is not in the shipped SNOMED subset, so this is "
        "a direct decision."),
    "mild persistent asthma": ("J45.9", "wider",
        "ICD-10 J45 has no severity axis, so 'mild persistent' is lost; J45.9 is the only target "
        "that does not invent a cause (J45.0 would assert allergic asthma)."),
    "asthma exacerbation, moderate": ("J45.9", "wider",
        "J45.9 keeps 'asthma' and loses both 'exacerbation' and 'moderate'; J46 status "
        "asthmaticus was rejected because it describes acute severe asthma and would overstate."),

    #knee osteoarthritis:
    "oa left knee": ("M17.9", "wider",
        "'OA' is osteoarthritis; ICD-10 has no left or right, so laterality is lost, and M17.1 "
        "was rejected because it also asserts 'primary', which the source never said."),
    "oa right knee": ("M17.9", "wider",
        "'OA' is osteoarthritis; ICD-10 has no left or right, so laterality is lost, and M17.1 "
        "was rejected because it also asserts 'primary', which the source never said."),
    "bilateral knee oa": ("M17.9", "wider",
        "M17.0 would keep 'bilateral' but also asserts 'primary' osteoarthritis, which would wrongly "
        "exclude secondary knee OA; the unspecified M17.9 loses 'bilateral' and invents nothing."),

    #official route is too generous
    "raised cholesterol": ("E78.5", "wider",
        "The vocabulary lists it as a synonym of Hyperlipidaemia, but a raised cholesterol alone is "
        "narrower than hyperlipidaemia (triglycerides are covered by E78.5 too), so the target is wider."),

    #ICD10 title
    "atrial fibrillation": ("I48", "wider",
        "Direct reading of the ICD-10 title: I48 is 'Atrial fibrillation and flutter', which is "
        "broader than the source, so the flutter is added to the category."),
    "gastro-oesophageal reflux disease": ("K21.9", "narrower",
        "K21.9 is the only reflux code in the shipped subset and its title says 'without "
        "oesophagitis', which the source never stated, so this asserts more than was written."),
    "depressive episode, mild": ("F32.0", "equivalent",
        "The same words as F32.0 'Mild depressive episode' in a different order, so nothing is "
        "gained or lost."),
}


def _category(code: str) -> str:
    return (code or "").split(".")[0]


@functools.lru_cache(maxsize=1)
def _presets() -> dict:
    path = Path(__file__).resolve().parent.parent / "data" / "problem_list.csv"
    out = {}
    try:
        with open(path, newline="", encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                if r.get("icd10_source"):
                    out[normalise(r["local_term"])] = r["icd10_source"].strip()
    except OSError:
        pass
    return out


def _derive(term: str, vocab: Vocab) -> list[dict]:
    key = normalise(term)
    out = []
    if key in DECISIONS:
        code, eq, why = DECISIONS[key]
        out.append({"icd10_code": code, "via": "manual", "reason": why})
    concept = vocab.snomed_by_text(key)
    if concept:
        row = vocab.official_target(concept["concept_id"])
        if row:
            if simple_name(concept["preferred_term"]) == simple_name(key):
                how = "names SNOMED '%s' (%s)" % (concept["preferred_term"], concept["concept_id"])
            else:
                how = "is a listed synonym of SNOMED '%s' (%s)" % (concept["preferred_term"], concept["concept_id"])
            why = "'%s' %s; the official map sends it to %s (%s), %s." % (
                term.strip(), how, row["icd10_code"], row["icd10_title"], row["equivalence"])
            if row["note"].strip():
                why += " " + row["note"].strip()
            out.append({"icd10_code": row["icd10_code"], "via": "official_map", "reason": why})

    title = vocab.icd10_by_text(key)
    if title:
        out.append({"icd10_code": title["code"], "via": "icd10_title",
                    "reason": "The term is word for word the ICD-10 title of %s ('%s')." % (
                        title["code"], title["title"])})

    # drops duplicate codes
    seen, uniq = set(), []
    for c in out:
        if c["icd10_code"] not in seen:
            seen.add(c["icd10_code"])
            uniq.append(c)
    return uniq


def simple_name(text: str) -> str:
    return " ".join(re.sub(r"[^\w ]+", " ", (text or "").casefold()).split())


def propose(term: str, local_code: str, vocab: Vocab) -> list[dict]:
    """Propose ICD-10 targets for one source row, best first.

    1. Work out cadidates from our own evidencee
    2. Then CHECK the sending system's preset against them. A preset that
       agrees is confirmed, and goes first if it is a code we hold one that disagrees is
       rejected and the rejection is written into the reason, so the 210 preset
       rows are verified and not trusted.
    """
    key = normalise(term)
    cands = _derive(term, vocab)
    preset = _presets().get(key, "")

    if preset:
        if cands:
            best = cands[0]
            if _category(preset) == _category(best["icd10_code"]):
                match = next((c for c in cands if c["icd10_code"] == preset), None)
                if match and vocab.icd10_exists(preset):
                    cands.remove(match)
                    cands.insert(0, {"icd10_code": preset, "via": "icd10_source",
                                     "reason": "Sending systems code %s, confirmed: %s" % (preset, match["reason"])})
                else:
                    best["reason"] += (" The sendding systems preset %s agrees at category level; "
                                       "we use the more specific %s because %s is not in our subset."
                                       % (preset, best["icd10_code"], preset))
            else:
                t = vocab.icd10(preset)
                best["reason"] += (" The sending systems preset %s (%s) was rejected: it is a different "
                                   "condition from %s." % (preset, t["title"] if t else "not in our subset",
                                                           best["icd10_code"]))
        elif vocab.icd10_exists(preset):
            cands.append({"icd10_code": preset, "via": "icd10_source",
                          "reason": "Sending systems code %s, which nothing in our vocabulary could check." % preset})
    return cands


def equivalence_for(term: str, icd10_code: str, vocab: Vocab) -> str:
    """Return the R4 equivalence value for one mapping, from EQUIVALENCES.
    """
    if not icd10_code:
        return "unmatched"
    key = normalise(term)
    dec = DECISIONS.get(key)
    if dec and dec[0] == icd10_code:
        return dec[1]
    concept = vocab.snomed_by_text(key)
    if concept:
        row = vocab.official_target(concept["concept_id"])
        if row and row["icd10_code"] == icd10_code:
            return row["equivalence"]
    title = vocab.icd10_by_text(key)
    if title and title["code"] == icd10_code:
        return "equivalent"
    return "inexact"


_GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]")
_NEGATION = re.compile(r"^(no|not|denies|nil|without|negative for)\b")
_ADMIN = re.compile(r"\b(consent|referred|referral|appointment|arthroscopy|procedure|discharge)\b")
_VAGUE = re.compile(r"^(\?|for review|see |query|unknown|n/?a\b)")


def classify_unmappable(term: str, local_code: str) -> str:
    """Say why a row could not be mapped. Return one of REASONS.

    a negation must be caught before anything else then administrative and
    procedure rows, which were never diagnoses then Greek, which this
    pipeline cannot read then text too vague for anyone to read  and last the
    default, a real concept with no home in our vocabulary.
    """
    key = normalise(term)
    if _NEGATION.search(key):
        return "negation"
    if (local_code or "").upper().startswith(("ADMIN", "PROC")) or _ADMIN.search(key):
        return "not_a_diagnosis"
    if _GREEK.search(key):
        return "free_text_other"
    if _VAGUE.search(key):
        return "too_vague"
    return "no_match"


# ---------------------------------------------------------------------------
# Written for you: the one that turns your three functions into a row of the
# concept map. Do not change it. If your map comes out wrong, the fault is in
# a function above, which is where the marks are anyway.
# ---------------------------------------------------------------------------

def map_row(row: dict, vocab: Vocab) -> dict:
    term = row["local_term"]
    local_code = row.get("local_code", "")
    proposals = propose(term, local_code, vocab)
    if proposals:
        best = proposals[0]
        return {
            "source_term": normalise(term),
            "source_code": local_code,
            "target_code": best["icd10_code"],
            "equivalence": equivalence_for(term, best["icd10_code"], vocab),
            "via": best["via"],
            "reason": best["reason"],
            "unmapped_reason": "",
        }
    return {
        "source_term": normalise(term),
        "source_code": local_code,
        "target_code": "",
        "equivalence": "unmatched",
        "via": "",
        "reason": "",
        "unmapped_reason": classify_unmappable(term, local_code),
    }
