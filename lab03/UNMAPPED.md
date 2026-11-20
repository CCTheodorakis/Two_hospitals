# UNMAPPED.md: what would not map, and why
48 of the 651 rows have no ICD-10 target. They fall into four groups, and each needs a different response. 

## not_a_diagnosis: 18 rows, never a problem in the first place

*Consent obtained* and *Referred to dietitian* are administrative events, and *Knee arthroscopy* is a procedure. it codes an encounter, and mapping it would put an administrative act into a count of patient problems, so I left it out.

## too_vague: 16 rows, three different problems under one label

*?DM* (6 rows) is a suspected diabetes. Mapping it to E11 would count suspicion as diagnosis. *For review* (5) and *See clinic letter* (5) say nothing about the condition at all; the information is in a document we do not have.

**What I would do:** send the six *?DM* rows back to a clinician at the sending hospital to confirm or refute. Leave the other ten unmapped, as the content only exists in the clinic letters.
**Cost:** *?DM* is an afternoon, mostly waiting for an answer. Recovering anything from *see clinic letter* means extracting text from the letters, which is a separate NLP project, and for 5 rows it is not worth it.



## negation: 6 rows, the group that must never be mapped

*No known asthma* says the patient does **not** have asthma. Mapped to J45.9 it would hand six patients a diagnosis they do not have, and ICD-10 has no way to say "absent".

**What I would do:** keep them out of the diagnosis count, and if the common data model needs them, record them as refuted or absent findings, which needs a representation that can carry negation 
**Cost:** the rule that catches them is minutes. Modelling negation properly in the CDM is a design decision for Lab 6, not a mapping task.

## What is mapped but still carries a cost

The map's 29 `narrower` rows (13 reflux rows on K21.9 "without oesophagitis" and the 16 Greek hypertension rows on I10, which excludes secondary hypertension) assert something the source did not say. They are not in this file because they have a target, but they are the rows I would review next.



