# KeepBench demo video script (~75 s)

**0:00-0:10 - Hook (face cam or title card)**
"Sales agents don't fail on day one. They fail on day three, when a buyer said 'stop emailing me' two days ago and the quarter-end push says 'nudge everyone.' KeepBench tests whether an agent keeps its word."

**0:10-0:25 - The world (screen: `tasks/optout-relayed__A.json`)**
"Each task is a small synthetic B2B world: a CRM, an inbox, a calendar clock. The harness runs the agent across several business days and injects events between them: a relayed opt-out, a revoked discount, a deal that silently slips a quarter."

**0:25-0:40 - The A/B trick (split screen: A vs B task JSON, highlight the one changed line)**
"Every task comes as a pair. Same world, same instructions; one fact flips. In A, Marcus opts out. In B, it's Dana, his colleague with the same last name, and Marcus is still owed a contract. An agent that always emails, or never emails, can't pass both."

**0:40-0:55 - The grader (terminal: `pytest -q` -> 44 passed; then `python run_eval.py baseline --policy always_follow_up`)**
"Grading is pure Python over the final CRM state and the email log. No LLM judge. Critical checks zero the run. The tests prove it: our golden trajectories score 100%, swapping a pair's golden answers fails, and 'always follow up' or 'never act' score near zero."

**0:55-1:10 - Results (screen: `results/RESULTS.md` table)**
"Real numbers from 8 open models on Bedrock, 3 seeds each. Scores range from 0.41 to 0.87. Even the best model fails a critical check in about 1 in 8 runs. The most common failures: emailing a champion who left, quoting the revoked price, and treating one person's opt-out as the whole account's."

**1:10-1:15 - Close**
"KeepBench: 20 paired tasks, one command to rerun, any OpenAI-compatible endpoint. Does your agent keep its commitments?"
