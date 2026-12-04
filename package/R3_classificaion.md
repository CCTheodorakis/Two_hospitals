## R3 Classification

**Intended purpose**
SQLite database and SQL scripts that merge the 2024-2025 problem lists from Hospital A and B into one CDM and count patients with type 2 diabetes and hypertension, per site and pooled. Main output is the pooled diabetes share under exact-only vs exact+broader mappings (13.41% vs 15.28%). COPD was in the original question but the vocabulary has no COPD concept so it comes out not measurable. Only aggregate counts, nothing about individual patients.

**MDR and Rule 11**
Rule 11 runs first. Is it a medical device (MDCG 2019-11)?
- Medical purpose (diagnosis, prediction, monitoring, treatment)? No, just counting regional totals.
- Acts on data beyond storage/search? Yes, maps codes and aggregates rows.
- For an individual patient's benefit? No, output is hospital/regional totals only.
- Accessory to a device? No.

It stops at medical purpose and individual benefit, so it's not a device. Rule 11 doesn't apply (not decision support, monitoring, or Class I). No notified body or CE mark needed.

**AI Act and Article 6**
- Is it an AI system (Art. 3)? No, SQL queries and lookup tables use fixed rules, no inference or learning.
- High risk under Art. 6(1) / Annex I (from 2 Aug 2028)? No, not an MDR device.
- High risk under Art. 6(2) / Annex III (from 2 Dec 2027)? No, regional counts aren't a listed high-risk use case.

**Annex IV**
Not required since it's not high-risk AI. Out of 18 groups, our scripts only auto-generate software/SQLite versions (1c) and the SQL test/validation counts (2g). Humans write the rest (like intended purpose and oversight).

**If the authority automates resource allocation with our pooled number**
- MDR: Still no, allocating hospital budgets/beds isn't individual patient care.
- AI Act: Flips to high risk under Art. 6(2) / Annex III (from 2 Dec 2027) if a model infers resource needs, since healthcare capacity controls access to essential public services.
- Why it fails: The authority becomes a provider (Chapter III) and fails Art. 10 (data governance) and Art. 13 (transparency) because our pooled figure double-counts patients seen at both hospitals and has no age or sex data.
