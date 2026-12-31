# ProofGuard benchmark baseline

| Suite | Cases | Valid cases | False positives | FP rate | Defects proven | Valid bounded | Unsupported / inconclusive | Errors | Avg ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| dev | 3 | 0 | 0 | 0.0% | 3 | 0 | 0 | 0 | 485.43 |
| validation | 15 | 6 | 0 | 0.0% | 9 | 6 | 0 | 0 | 502.53 |
| overall | 18 | 6 | 0 | 0.0% | 12 | 6 | 0 | 0 | 499.68 |

False-positive rate uses all ground-truth VALID cases as the denominator. A suite with no VALID cases is displayed as 0.0% and provides no false-positive-rate evidence.

Unsupported and inconclusive cases are abstentions. A defect counts as proven only when Deno confirms its counterexample. Elapsed time includes worker startup.
