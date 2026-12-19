# Evaluation and reviewer workflow

The deterministic verifier compares each draft to the independently computed reference during benchmarking and to the approved SQL output during a review. Review artifacts expose the aggregate evidence even when reporting or verification escalates. The dashboard uses these artifacts to capture a human approval, correction, or return decision.

## Standalone verifier

The synthetic suite contains two correct drafts and six flawed drafts with adjudicated labels. It tests incorrect counts, wrong medians, seconds reported as minutes, missing groups, duplicate groups, and unsupported groups. We ran the same eight cases through deterministic checking, Qwen2.5-0.5B-Instruct Q4_K_M, and the combination. The model ran on local llama.cpp b8500 with schema-constrained responses, temperature 0, seed 42, and a 256-token output limit.

| Verifier | Correct | False accepts | False rejects |
| --- | ---: | ---: | ---: |
| Deterministic | 8/8 | 0 | 0 |
| Local Qwen | 2/8 | 6 | 0 |
| Combined | 8/8 | 0 | 0 |

The model accepted every draft in this fixture set. The deterministic verifier caught all six incorrect drafts. These scenarios test structured numerical and coverage checks. Assessing interpretation, attribution, or causal reasoning would require a separate benchmark with adjudicated prose.

## End-to-end run on the public MIMIC-IV-ED demo

The same local model and adapter ran the ten cohort queries used in v0.1, once per workflow. Six queries had insufficient evidence and correctly abstained in all modes.

| Workflow | Correct drafts of four eligible cohorts | Correct abstentions | Escalated with evidence |
| --- | ---: | ---: | ---: |
| SQL and template | 4/4 | 6 | 0 |
| Single model agent | 3/4 | 6 | 1 |
| Multi-agent with verification | 3/4 | 6 | 1 |
| Multi-agent with verifier removed | 3/4 | 6 | 1 |

Each model-backed mode produced one draft that failed validation before verification. The failed cohort differed between modes, so the end-to-end results do not isolate the effect of the verifier. This exploratory CPU run shared the model server with the standalone verifier study. To measure the verifier's causal contribution, replay identical saved drafts across all verifier configurations. The standalone study already holds the drafts fixed and shows the deterministic checks' effect on this fixture set. The end-to-end findings are specific to this small dataset, prompt, and model configuration.
