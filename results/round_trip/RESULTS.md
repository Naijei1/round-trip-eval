| Model | Pass rate | Fake $ caught | Real $ wrongly flagged | Mean adj. revenue error | Runs |
|---|---|---|---|---|---|
| baseline_flag_every_reciprocal | 0% | 61% | 30.3% | 25.1% | 16 |
| baseline_flag_none | 0% | 0% | 0.0% | 17.9% | 16 |
| baseline_naive_cycle_detector | 0% | 100% | 79.8% | 80.6% | 16 |
| baseline_oracle_labels | 100% | 100% | 0.0% | 0.0% | 16 |
| gpt-6.2-sol | 100% | 100% | 0.0% | 0.0% | 16 |
| gpt-oss-120b | 0% | 16% | 6.6% | 20.2% | 16 |
| haiku-5-5 | 12% | 29% | 1.4% | 65.5% | 16 |
| kimi-k2.5 | 6% | 40% | 4.2% | 72.7% | 16 |
| opus-5-5 | 100% | 100% | 0.5% | 0.2% | 16 |
| qwen3-8b-modal | 0% | 28% | 8.4% | 53.6% | 8 |
| sonnet-5-5 | 94% | 100% | 1.0% | 1.3% | 16 |
