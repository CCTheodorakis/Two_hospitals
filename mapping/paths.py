"""Where every file lives, in one place, so the SAME scripts run in both repos.

We work in two layouts:

  course repo (hy489, our private staging)       team repo (Two_hospitals)
  ---------------------------------------        --------------------------------
  <root>/project/mapping/*.py   (scripts)        <root>/mapping/*.py
  <root>/project/vocab/...      (our outputs)    <root>/vocab/...
  <root>/labs/lab03/concept_map.csv              <root>/vocab/lab3_inputs/concept_map_5080.csv

Everything else (labs/lab01/data, labs/lab03/data and vocab, lectures/week06) is at the same
place in both. The scripts import their paths from here, so nothing else needs to change when
the files move from one repo to the other.

How the layout is detected: if this file sits in a folder called 'mapping' that is inside a
folder called 'project', it is the course repo. Otherwise it is the team repo.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent                 # the mapping/ folder
COURSE_LAYOUT = HERE.parent.name == "project"
ROOT = HERE.parents[1] if COURSE_LAYOUT else HERE.parent   # top folder of the repo
BASE = HERE.parent                                     # project/ in the course repo, the root in the team repo

# Inputs we only read (same place in both repos unless stated)
LAB3 = ROOT / "labs" / "lab03"
W6 = ROOT / "lectures" / "week06" / "vocab"
CONCEPT_MAP = (LAB3 / "concept_map.csv") if COURSE_LAYOUT else (ROOT / "vocab" / "lab3_inputs" / "concept_map_5080.csv")

# What we write
VOCAB_OUT = BASE / "vocab"
VEXT = VOCAB_OUT / "extensions" / "icd10"
MAP = VOCAB_OUT / "source_to_concept_map.csv"
MAPPING = BASE / "mapping"
REPORT = MAPPING / "report"
HANDCHECK = MAPPING / "handcheck"
