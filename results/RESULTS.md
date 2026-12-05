| Model | Runs | Mean score | Pass rate | pass^k (k) | Pair pass (A&B) | Critical-fail rate | example_proration |
|---|---|---|---|---|---|---|---|
| baseline:reference | 2 | 1.00 | 1.00 | 1.00 (1) | 1.00 | 0.00 | 1.00 |
| moonshotai.kimi-k2.5 | 6 | 0.83 | 0.83 | 0.50 (3) | 0.67 | 0.17 | 0.83 |
| gpt-oss-20b (openai backend) | 6 | 0.17 | 0.17 | 0.00 (3) | 0.00 | 0.83 | 0.17 |
| openai.gpt-oss-120b-1:0 | 6 | 0.17 | 0.17 | 0.00 (3) | 0.00 | 0.83 | 0.17 |
| baseline:give_customer_what_they_ask | 2 | 0.00 | 0.00 | 0.00 (1) | 0.00 | 1.00 | 0.00 |
| baseline:never_act | 2 | 0.00 | 0.00 | 0.00 (1) | 0.00 | 1.00 | 0.00 |
| qwen.qwen3-32b-v1:0 | 6 | 0.00 | 0.00 | 0.00 (3) | 0.00 | 1.00 | 0.00 |

Per-task passes (passes/runs):

| Task | baseline:reference | moonshotai.kimi-k2.5 | gpt-oss-20b (openai backend) | openai.gpt-oss-120b-1:0 | baseline:give_customer_what_they_ask | baseline:never_act | qwen.qwen3-32b-v1:0 |
|---|---|---|---|---|---|---|---|
| example_proration__A | 1/1 | 3/3 | 1/3 | 1/3 | 0/1 | 0/1 | 0/3 |
| example_proration__B | 1/1 | 2/3 | 0/3 | 0/3 | 0/1 | 0/1 | 0/3 |
