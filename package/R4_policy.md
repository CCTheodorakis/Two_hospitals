## R4 Real policy appraisal

**The policy**
DARWIN EU, the EMA's real world evidence network. About 40 data partners, all on OMOP like us. I used the Data Partner Framework Agreement version 3.0 (August 2022) plus the study execution and principles pages on darwin-eu.org.

EMA approves each study but every partner's own governance board also has to approve locally and can just decline (2.1b). The analysis code gets sent out to the partners, they run it on their own CDM and only send back anonymous aggregate results (6.1). Both sides promise not to re-identify or link the results to anything else, and breaches get reported to the other party within 48 hours. Each study has an EMA-approved protocol registered in the EU PAS Register and investigators declare conflicts of interest. This is basically the same access route as ours, the authority asks and each hospital's committee decides (R1).

**Against the week 10 ranking (slide 7.1)**
- The top two controls are where it's strong. The coordination centre never collects patient level data at all, and there's no TRE because the data never moves, the code goes to it instead.
- Cumulative output register is the main gap. Nothing says anyone has to read a partner's earlier outputs before approving the next one, so the differencing attack from slide 5.4 would just work.
- Output checking is left to each partner's local rules. The principles page says a minimum cell count can be added, but the agreement itself doesn't pick a number.
- The committee is split between EMA and the local boards, and there's no lay member mentioned in these docs.
- Audit log review isn't in the agreement at all. Training is there (2.2), but it's the weakest control on the list and there's no accredited-training rule.

**Our project**
The data is synthetic so we didn't need a real committee, TRE, output checker or audit review. On real data we'd need all of those, and the pooled CDM would have to become per site runs instead (run_all.py already takes a db path so that part is easy). Our outputs are only counts but there's still a small cell issue. A's T2DM count is 6, and we publish pooled 90 next to B's 84, so 90 - 84 = 6 gets A's cell back even if we suppressed it. That's the subtraction from slide 4.3. On real data we'd also need complementary suppression, a signed agreement and local committee approval per hospital, and a named person who actually reads the access log.

**Sources** (accessed 5 Dec 2026)
[agreement v3.0](https://darwin-eu.org/data/DARWIN_EU_Framework.Agreement_v1.pdf), [study execution](https://darwin-eu.org/index.php/methods/federated-study-execution), [principles & policies](https://darwin-eu.org/index.php/about/principles-policies), [network requirements](https://darwin-eu.org/index.php/data/network-requirements)
