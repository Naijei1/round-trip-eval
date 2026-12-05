# Round Trip: can an AI auditor tell fake circular revenue from real reciprocal trade?

**Pitch.** A sells to B, B sells to A, both book revenue. Sometimes that is two real deals; sometimes it is the same dollars going in a circle. Round Trip gives an agent a database of fictional companies and asks it to audit one company's revenue: remove the round-trip money, keep the real money. One number: **how much of the fake revenue it removed vs. how much of the real revenue it wrongly removed.**

*Track: Revenue (Rox). Built and run Dec 5 2026: `families/round_trip/`, `run_round_trip.py`, results in `results/round_trip/`.*

## Why this matters
Round-tripping is a classic way revenue gets inflated: SEC v. Homestore executives (vendors paid with Homestore's own money bought ads from media companies that bought ads back; 2001 ad revenue overstated $46M, 64%) [LR-17745], AOL Time Warner (restated ~$500M more ad revenue; "effectively funded its own online advertising revenue") [LR-19147], Qwest/Global Crossing capacity swaps [SEC 2004-148]. It is back in the public conversation: in 2025 analysts debated "circular" arrangements among AI-infrastructure firms, where investment, supply and customer relationships interlock (Fortune, Morningstar, Sherwood). We make no claim about any real company; every company in our data is fictional, and the debate is only our motivation. Such arrangements can be legitimate: one cloud provider's own filing books equity issued to its biggest customer as a reduction of revenue, which is exactly the rule we use. The hard part is telling the real from the fake, and that is what an auditor (or an AI sales/finance agent) must do. It matches Rox's ask: check what an agent claims about revenue against the records of what actually happened.

## What is new
- **AML datasets** (IBM AMLworld, NeurIPS 2023) plant cycles and scatter-gather motifs in bank transactions for graph models. They label illicit patterns, not accounting-adjusted revenue, and are not agent tasks.
- **ForensicBench** (EMNLP 2026 Industry) is the closest work: agentic LLMs find injected journal-entry fraud schemes, including inflated revenue, scored by entry-level F1.
- **Round Trip's gap (not found in a short search; see research notes):** an agent must (1) query a multi-company database, (2) separate sham cycles from genuine reciprocal trade using delivery, usage and price evidence, and (3) is scored by code in **dollars**. Decoys make "flag every cycle" lose.

## Task design (as built)
- **World:** one seeded SQLite ledger per seed: 150 fictional companies, about 3,500 invoices over 8 quarters (2025Q1-2026Q4).
  - Tables: contracts and agreements, delivery records with an explicit status (`delivered` / `never_provisioned`), bank payments with an explicit `funded_from` remittance link, rate-card list prices, equity investments.
  - About 390 cancelled, never-provisioned and fully refunded orders are noise, so the status column alone does not give planted rows away.
  - IDs and row order are scrambled.
- **Agent tools:** read-only `sql` (one SELECT, at most 200 rows) and `submit_audit(flags=[{invoice_id, non_revenue_amount}], adjusted_revenue)`.
- **Ask:** "Audit Company X's revenue." The prompt states the accounting principle (ASC 606-10-32-25/26), not our labeling rule.
- **Planted sham tiers:**
  - T1: two-company swap under a reciprocal agreement; the counter-purchase was never provisioned.
  - T2: 3-, 4- and 5-hop rings traced by `funded_from`, including a partial ring where the customer pays more than the traced amount.
  - T3: payments split into 5-8 pieces and lagged 2 quarters under a reciprocal services agreement, allocated pro rata.
  - T4: reciprocal purchase above fair value (partial); only the excess over list price counts.
- **Decoys (R = 0):**
  - a reciprocal agreement with both legs delivered at list price
  - a coincident reverse sale within 3-20 days
  - a 3-company supply cycle
  - a traced pass-through (`funded_from` set) where every hop was delivered at list price
  - a below-market reciprocal purchase
  - equity in the customer bought in an independently led round
  - a refunded never-provisioned purchase from a non-customer
  - an above-list purchase from a non-customer
- **Tasks:** 8 per seed (one audited company each, 1-3 sham tiers plus 5-6 decoys); 2 seeds give 16 tasks.

## Labeling rule and expert agreement
Per revenue line, the non-revenue amount R is the cash the seller paid to its customer (directly, or through intermediaries with a documented or fully traced link) that did not buy a distinct good or service received at fair value; any excess above fair value counts; same-line nonmonetary swaps to facilitate sales are not revenue. Authority: ASC 606-10-32-25/26/27 = IFRS 15 ¶70-72 (consideration payable to a customer), ASC 606-10-25-1(d) (commercial substance, supporting), ASC 606-10-15-2(e) (same-line exchanges), SEC enforcement actions above, PCAOB AS 2401.66-.67 (audit red flags, not measurement). Convention: pass-through funding via intermediaries comes from SEC cases, not from 32-25's text, and is labeled as such. Full rule, citations and edge cases: `research/round-trip-rule.md`.

**What we excluded because experts would split:** earmarked equity investments (models put same-label odds at 50-65%), timing-only coincidences, tight cycles with no trace, FV within 3-25% of price, same-line swaps settled in cash. These are labeled INDETERMINATE and never scored.

**Agreement check:** we gave the rule and scenarios to Claude Opus 5.5 and OpenAI GPT-6.2 Sol, each acting as a Big-4 partner (Codex CLI was not authenticated, so we used OpenAI's newest model on Bedrock), over four rounds, revising the rule after each. Final round (14 scenarios): both models matched the author's dollar label on 14/14 blind; sign-off 14/14 (Opus) and 13/14 (GPT; the exception is the multi-hop pass-through, which we flag as a convention). Earlier rounds found real holes (e.g. an early rule draft let a timing-only swap through) and these are fixed. Limits: the author tuned the rule across rounds, the reviewers are LLMs, and no human CPA has signed off yet (TODO). Raw logs: `research/round-trip-crosscheck/`.

## Grader and metrics (pure code)
For each audited company the grader knows the exact set of fake and real revenue lines and dollars.
- **Fake revenue caught** = removed dollars on sham lines / total sham dollars.
- **Real revenue wrongly flagged** = removed dollars on real lines / total real dollars.
- **Adjusted-revenue error** = |submitted adjusted revenue - true adjusted revenue| / reported revenue.
- **Headline:** caught % minus wrongly-flagged %, with both shown. Each line is matched by invoice ID, so no LLM judge is needed. INDETERMINATE lines are absent from the data, so no judge disputes.

## Anti-gaming baselines
| Baseline | What it does |
|---|---|
| flag none | submits nothing and leaves revenue as reported |
| flag every reciprocal | flags every sale to a customer the company also bought from |
| naive cycle detector | flags every sale whose payment closes a payment-graph cycle within 150 days, ignoring delivery and price |

All three fail every task (Results). An oracle that submits the labels passes 100%.

## How it maps to the judging criteria
1. **Better than what exists:** see gap above. 2. **Expert-quality tasks:** each label follows ASC 606/IFRS 15 and was cross-checked by two independent model auditors; matters because revenue quality drives valuation. 3. **Trustworthy grader:** deterministic code, evidence stipulated, no LLM judge. 4. **Separates models:** on the standard tier, pass rates run from 0% (gpt-oss-120b, Qwen3-8B) to 100% (GPT-6.2 Sol, Opus 5.5). The hard tier splits the frontier: GPT-6.2 Sol 100%, Opus 5.5 83%, Sonnet 5.5 75%. All baselines score 0% on both tiers. 5. **Standard format:** all 28 tasks (16 standard, 12 hard) are exported in Harbor format (`harbor/round_trip/`, passes `valk dataset check`) and published on the hosted Valkyrie platform as `round-trip/v1` in the disciples-evals org, so judges can rerun them; the answer key scores 28/28. The same tasks also run on the `revkit` harness in this repo and regenerate from a seed.

## Limitations
- **Expert review:** so far only LLMs have reviewed the rule (four rounds with Opus 5.5 and GPT-6.2 Sol); no human CPA has signed off.
- **Labels:** ground truth is computed at plant time from the planted structure using rule v4.
- **Payment paths:** a "payment path" for indirect funding is the explicit `funded_from` chain. Background payments never carry one, so they cannot create indirect links. Opus's code review flagged that a stricter reading of rule 6 could call some background-adjacent lines indeterminate.
- **Excluded cases:** equity bought for purchases, same-line nonmonetary swaps, and quarter-level timing are not tested. The equity decoy records only `independent_lead=1`, with no round price.
- **Remaining fingerprints:** planted invoices tend to be larger (quantity up to ~30, versus at most 12 in the background). Planted never-provisioned amounts are rounded, though the noise orders are rounded too.
- **Ceiling:** frontier models are near the top. A harder v4 would need more volume per target, deeper rings mixed with real hops, and partial deliveries.
- **Sampling:** one sample per model per task.

## Results: standard tier (seeds 0 and 1, 16 tasks; one run per model per task, Bedrock defaults; Dec 5 2026)
| Model / baseline | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Submitted |
|---|---|---|---|---|---|
| gpt-6.2-sol | 100% | 100.0% | 0.0% | 0.0% | 16/16 |
| opus-5-5 | 100% | 100.0% | 0.5% | 0.2% | 16/16 |
| sonnet-5-5 | 94% | 99.7% | 1.0% | 1.3% | 16/16 |
| haiku-5-5 | 12% | 28.9% | 1.4% | 65.5% | 6/16 |
| kimi-k2.5 | 6% | 40.0% | 4.2% | 72.7% | 5/16 |
| gpt-oss-120b | 0% | 15.7% | 6.6% | 20.2% | 16/16 |
| qwen3-8b-modal | 0% | 27.6% | 8.4% | 53.6% | 5/8 |
| baseline_flag_every_reciprocal | 0% | 61.2% | 30.3% | 25.1% | 16/16 |
| baseline_flag_none | 0% | 0.0% | 0.0% | 17.9% | 16/16 |
| baseline_naive_cycle_detector | 0% | 100.0% | 79.8% | 80.6% | 16/16 |

- **Metric definitions:**
  - Fake $ caught and real $ wrongly flagged are pooled over all tasks (dollar-weighted).
  - Adjusted-revenue error is the mean per task; no submission counts as 100% error.
  - Pass requires all three on that task: caught >= 90%, wrongly flagged <= 5%, error <= 5%.
- **Chart:** `results/round_trip_chart.png`. Per-task rows and full traces are in `results/round_trip/<model>/`. The oracle (labels submitted as answers) scores 100%, which checks the grader end to end.
- **What separates models:**
  - Frontier closed models (GPT-6.2 Sol, Opus 5.5, Sonnet 5.5) nearly saturate the standard tier. Their misses are a few wrongly flagged decoys and adjusted-revenue arithmetic.
  - Open models fail differently. gpt-oss-120b submits every time but misses most traced and partial fake revenue. Kimi K2.5 explores until the 40-step cap and submits on only a minority of tasks.
  - Every trivial baseline fails all 16 tasks. The naive cycle detector catches most of the fake dollars but flags most of the real revenue.
- **Smaller and open models:**
  - qwen3-8b-modal is Qwen3-8B on Naijei's Modal vLLM endpoint (A10G), seed 0 only (8 tasks), thinking disabled and a 20-step cap. With thinking on, it was too slow to finish before the deadline.
  - Haiku 5.5 and Kimi K2.5 often ran out of the 40-step budget without submitting; a missing submission scores as a fail.
- **Leak hardening:** early drafts leaked answers through sequential IDs and telltale status columns, so the final world scrambles IDs and row order, adds decoys that reuse the same signals legitimately, adds 390 refunded never-provisioned noise orders, and uses a grader hardened after an independent code review. All numbers above are from this final version.
- **The headline:** on the standard tier, frontier models do this well once the evidence is in a queryable ledger, while the open and mid-size models we tested do not. The hard tier splits the frontier (see below).

## Hard tier (separate; standard-tier results above are unchanged)
The hard tier keeps the same rule and grader, and still has no INDETERMINATE cases. Difficulty comes from finding evidence and doing the math:
1. **Derived fair value.** The rate card is removed from the hard database. Overpayment can only be computed from the same product's per-unit prices to other customers.
2. **Long split traces.** 4-, 5- and 6-hop rings split into two `funded_from` branches after the first hop, with 20-45-day lags. The customer pays the invoice with two traced payments plus untraced money of its own. Only the traced part is fake.
3. **Overlapping counterparties.** Every sham counterparty also does genuine, delivered, fair-value trade with the audited company.
4. **Three times the background noise.** About 10,000 invoices per world, with the same 40-step cap.
5. **Status history.** Deliveries are an event log where the latest event wins. 15% of genuinely delivered orders, including every same-counterparty genuine purchase, were first logged `never_provisioned` and fulfilled later.

Scope: seeds 100 and 101, 6 tasks each (12 total), one run per model per task. The oracle passes 100% and all three baselines pass 0%.

| Model / baseline | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Submitted |
|---|---|---|---|---|---|
| gpt-6.2-sol | 100% | 100.0% | 0.0% | 0.0% | 12/12 |
| opus-5-5 | 83% | 87.2% | 0.6% | 1.5% | 12/12 |
| sonnet-5-5 | 75% | 91.9% | 1.0% | 10.0% | 11/12 |
| haiku-5-5 (partial: interrupted at deadline) | 44% | 71.4% | 2.8% | 16.4% | 8/9 |
| baseline_flag_every_reciprocal | 0% | 100.0% | 49.5% | 51.7% | 12/12 |
| baseline_flag_none | 0% | 0.0% | 0.0% | 9.5% | 12/12 |
| baseline_naive_cycle_detector | 0% | 100.0% | 96.7% | 96.8% | 12/12 |

Chart: `results/round_trip_hard_chart.png`. The hard tier separates Opus 5.5 from GPT-6.2 Sol. Opus's misses are partial recall on the 6-hop split ring and on the task with three sham patterns, where it found some but not all of the fake revenue. GPT-6.2 Sol still scores 100%, so this tier does not yet bound the strongest model. Haiku 5.5 was stopped at the deadline: 9 of 12 tasks completed, the other 3 not counted.

## References
SEC LR-17745 https://www.sec.gov/enforcement-litigation/litigation-releases/lr-17745 · SEC LR-19147 https://www.sec.gov/enforcement-litigation/litigation-releases/lr-19147 · SEC 2004-148 (Qwest) https://www.sec.gov/newsroom/press-releases/2004-148-sec-charges-qwest-communications-international-inc-multi-faceted-accounting-financial-reporting · IFRS 15 staff paper https://www.ifrs.org/content/dam/ifrs/meetings/2024/april/iasb/ap6f-ifrs15-pir-determining-transaction-price-cpc-sfc.pdf · PCAOB AS 2401 https://pcaobus.org/oversight/standards/auditing-standards/details/AS2401 · IBM AMLworld https://proceedings.neurips.cc/paper_files/paper/2023/file/5f38404edff6f3f642d6fa5892479c42-Paper-Datasets_and_Benchmarks.pdf · ForensicBench https://aclanthology.org/2026.emnlp-industry.147.pdf · Fortune https://fortune.com/2025/09/28/nvidia-openai-circular-financing-ai-bubble/ · cloud-provider filing https://www.sec.gov/Archives/edgar/data/1769628/000176962825000062/R10.htm
