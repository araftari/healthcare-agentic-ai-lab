# v0.1 benchmark

## Public-data run

The workflow was executed on the original PhysioNet MIMIC-IV-ED Demo v2.2 edstays file. Deterministic replay used five runs of ten cohort queries each, including all dispositions combined and one query per allowed disposition. The reference calculates medians independently in Python. A case matches when the draft contains the complete expected claims or the workflow correctly reports insufficient evidence.

| Workflow | Matched cases | Drafts with unsupported or missing claims |
| --- | ---: | ---: |
| SQL and template | 50/50 | 0 |
| Single agent in replay | 50/50 | 0 |
| Multi-agent in replay | 50/50 | 0 |
| Multi-agent with verifier removed in replay | 50/50 | 0 |

Fifty cases per workflow include repeated cohorts. They are useful for checking reproducibility and latency instrumentation. They provide no estimate of statistical uncertainty or generalization. The shared deterministic reporting path explains the agreement. No live-model comparison was run for this release.

## Controlled regression

The synthetic regression test supplies an incorrect median to the reporting stage and simulates a verifier that accepts it. The deterministic comparison in multi-agent mode blocks the draft. The ablation admits the incorrect draft and the benchmark flags it. This measures the enforcement path rather than model quality.

## Next validation study

Pre-register cohorts and measures. Include missing evidence, conflicting evidence, and realistic drafting mistakes. Pin the dataset, runner, prompts, and model version. Record per-case disposition, end-to-end latency, token usage if available, and reviewer correction time. Have reviewers independently adjudicate a sample of claims and log disagreements. Report cohort-specific results and use patient-level resampling if estimating intervals from encounter-level data. External validation requires an independently governed dataset from another site.
