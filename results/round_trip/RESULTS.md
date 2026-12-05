| Model | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Runs |
|---|---|---|---|---|---|
| opus-5-5 | 75% | 100% | 0.0% | 1.4% | 8 |
| baseline_flag_every_reciprocal | 0% | 56% | 26.0% | 25.0% | 16 |
| baseline_flag_none | 0% | 0% | 0.0% | 16.0% | 16 |
| baseline_naive_cycle_detector | 0% | 86% | 74.5% | 73.0% | 16 |
| baseline_oracle_labels | 100% | 100% | 0.0% | 0.0% | 16 |
| gpt-6.2-sol | 100% | 100% | 0.0% | 0.0% | 16 |
| gpt-oss-120b | 0% | 18% | 6.5% | 17.9% | 16 |
| kimi-k2.5 | 6% | 40% | 4.7% | 53.2% | 16 |
| opus-5-5 | 94% | 99% | 0.7% | 0.7% | 16 |
| sonnet-5-5 | 75% | 100% | 2.4% | 3.2% | 16 |
