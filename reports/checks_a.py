import sqlite3

c = sqlite3.connect("lectures/week06/cdm.db")

print("A, 2024-2025: distinct persons, condition rows")
print(c.execute(
    "select count(distinct person_id), count(*) from condition_occurrence "
    "where condition_start_date between '2024-01-01' and '2025-12-31'"
).fetchone())

print("Any COPD / pulmonary concept in the vocabulary:")
print(c.execute(
    "select concept_id, concept_name from concept "
    "where lower(concept_name) like '%copd%' "
    "or lower(concept_name) like '%pulmonary%'"
).fetchall())

print("Concept 2000000004:")
print(c.execute(
    "select concept_id, concept_name from concept where concept_id = 2000000004"
).fetchall())