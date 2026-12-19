# v0.1 benchmark

## Public-data run

The workflow was executed on the original PhysioNet MIMIC-IV-ED Demo v2.2 edstays file. Deterministic replay used five runs of ten cohort queries each, including all dispositions combined and one query per allowed disposition. The reference calculates medians independently in Python. A case matches when the draft contains the complete expected claims or the workflow correctly reports insufficient evidence.

| Workflow | Matched cases | Drafts with unsupported or missing claims |
| --- | ---: | ---: |
| SQL and template | 50/50 | 0 |
| Single agent in replay | 50/50 | 0 |
| Multi-agent in replay | 50/50 | 0 |
| Multi-agent with verifier removed in replay | 50/50 | 0 |

Fifty cases per workflow include repeated cohorts. They are useful for checking reproducibility and latency instrumentation. They provide no estimate of statistical uncertainty or generalization. The shared deterministic reporting path explains the agreement.

## Local model comparison

The same public MIMIC-IV-ED demo was evaluated once with Qwen2.5-0.5B-Instruct Q4_K_M using llama.cpp b8500 on CPU. The adapter used temperature 0, seed 42, and a 256-token generation limit. See the README for the reproduction command. The [official GGUF repository](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF) provides the model file. Its SHA-256 was `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.

| Workflow | Matched outcomes | Correct abstentions | Escalations with reference evidence | Unsupported or incomplete drafts released for review |
| --- | ---: | ---: | ---: | ---: |
| SQL and template | 10/10 | 6 | 0 | 0 |
| Single model agent | 6/10 | 6 | 4 | 0 |
| Multi-agent with verification | 6/10 | 6 | 4 | 0 |
| Multi-agent with verifier removed | 6/10 | 6 | 4 | 0 |

All six matching model-backed cases were small or absent cohorts that abstained before model inference. The four cases with usable evidence escalated in every model-backed workflow. The multi-agent verifier recorded zero rejections because the reporting stage did not produce acceptable review drafts. The benchmark groups formatting errors, model execution failures, and invalid drafts under escalation with evidence, so it does not establish the exact breakdown. The case set also includes an all-dispositions query that overlaps with the individual cohorts. This run shows no benefit from the model-backed workflows for this model and prompt setup. End-to-end median latency across these ten cases mostly reflects the six abstentions and cannot characterize model-generation speed.

## Controlled regression

The synthetic regression test supplies an incorrect median to the reporting stage and simulates a verifier that accepts it. The deterministic comparison in multi-agent mode blocks the draft. The ablation admits the incorrect draft and the benchmark flags it. This measures the enforcement path rather than model quality.

## Next validation study

Pre-register cohorts and measures. Include missing evidence, conflicting evidence, and realistic drafting mistakes. Pin the dataset, runner, prompts, and model version. Record per-case disposition, end-to-end latency, token usage if available, and reviewer correction time. Have reviewers independently adjudicate a sample of claims and log disagreements. Report cohort-specific results and use patient-level resampling if estimating intervals from encounter-level data. External validation requires an independently governed dataset from another site.
