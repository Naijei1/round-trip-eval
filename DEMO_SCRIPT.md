# Round Trip: 60-90 second demo script

**0:00-0:10 | Hook.** On screen: two arrows between two logos.
"Company A pays B. B pays A back. Both book revenue. Sometimes that's two real deals, and sometimes it's the same dollars going in a circle. Homestore and AOL paid SEC penalties for this, and in 2025 people started asking about 'circular' AI deals. Can an AI auditor tell the difference?"

**0:10-0:25 | The world.** On screen: the `sqlite3` schema, then a row count.
"Round Trip generates a ledger of 150 fictional companies with about 3,000 invoices over 8 quarters. It has contracts, delivery records, bank payments with remittance traces, and equity investments. We plant sham round trips at rising difficulty: a two-company swap, rings of three to five hops, split and lagged payments, and overpayment above fair value. Around them we plant decoys: real reciprocal trade, real supply-chain cycles, traced payments that bought real goods, and refunds."

**0:25-0:40 | The rule.** On screen: `research/round-trip-rule.md` table.
"Labels follow ASC 606 consideration payable to a customer. Money a seller pays its customer reduces revenue, unless it bought a real good at fair value. Two model auditors and I iterated the rule over four rounds until all three of us agreed. Anything an expert could argue about is excluded."

**0:40-0:55 | Agent run.** On screen: a trace from `results/round_trip/opus-5-5/traces/`.
"The agent gets read-only SQL and a submit tool. Here Opus traces a funded_from chain back to its own payment, flags the invoice, and recomputes revenue."

**0:55-1:15 | Results.** On screen: `results/round_trip_chart.png`.
"The grader is pure code: dollars of fake revenue caught versus dollars of real revenue wrongly flagged. A naive cycle detector catches all the fake money but flags 80% of the real money, and it fails every task. On the standard tier, GPT-6.2 Sol and Opus 5.5 pass 100%, Sonnet passes 94%, and Haiku, Kimi, gpt-oss and Qwen pass 12% or less."
On screen: `results/round_trip_hard_chart.png`.
"On the hard tier, fair value is hidden, traces split across six hops, and delivery status changes over time. Opus drops to 83% while GPT-6.2 Sol still aces it. [Read the Sonnet and Haiku hard-tier numbers from WRITEUP.md.]"

**1:15-1:25 | Close.**
"Round Trip checks a model's revenue claims against what actually happened in the records. It's seeded, rerunnable, and graded entirely by code."
