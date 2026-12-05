| Model | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Runs |
|---|---|---|---|---|---|
| baseline_flag_every_reciprocal | 0% | 100% | 49.5% | 51.7% | 12 |
| baseline_flag_none | 0% | 0% | 0.0% | 9.5% | 12 |
| baseline_naive_cycle_detector | 0% | 100% | 96.7% | 96.8% | 12 |
| baseline_oracle_labels | 100% | 100% | 0.0% | 0.0% | 12 |
| gpt-6.2-sol | 100% | 100% | 0.0% | 0.0% | 12 |
| haiku-5-5 | 44% | 71% | 2.8% | 16.4% | 9 |
| opus-5-5 | 83% | 87% | 0.6% | 1.5% | 12 |
| sonnet-5-5 | 75% | 92% | 1.0% | 10.0% | 12 |
