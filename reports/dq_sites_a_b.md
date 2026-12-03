# Cross-site data quality notes

## Hospital B unmapped share

The mapping report uses all 651 source problem-list rows: 134 rows have
`concept_id = 0`, or **20.6%**. The earlier ETL check divided those 134
condition rows by the 595 rows routed to `condition_occurrence`, giving
**22.5%**. These percentages use different denominators; the latter excludes
56 observation-domain rows. The check now counts unmapped rows in both CDM
tables and divides by all source rows, matching the mapping report.

The 20% quality threshold is still exceeded (20.6%), so this remains a
reported failure, not a pass. The unmapped rows stay in the analysis
denominator.

## COPD result

The supplied vocabulary has no COPD target concept, and the mapping report
finds no COPD term or code in Hospital B's source. Therefore the project
cannot identify COPD cases at either site or pooled. The result table now
labels COPD **not measurable** and leaves its case counts and percentages
blank; the previous zero was not evidence that no patients had COPD.