# Security and safety

## Intended use

The lab supports retrospective ED throughput research and education. Use it to evaluate aggregate reporting and review workflow behavior. Diagnosis, triage, treatment, patient-facing advice, and autonomous clinical actions are outside the project's scope.

## Controls and verification

| Risk | Control | Residual risk |
| --- | --- | --- |
| Wrong or incomplete model claims | Working reviews require exact numerical agreement with the approved SQL output. The model verifier may escalate in multi-agent mode. The dashboard checks the evidence again before enabling approval. | Agreement verifies the calculation and draft coverage. Cohort definitions, data quality, interpretation, and fitness for a new setting require review. |
| Experimental drafts mistaken for approved work | The verifier ablation is available through benchmarking only. Release recomputes the fixed query and requires approval linked to the current policy report and a privacy review reference. | Reviewer references are self-declared in this lab. Use an institutional identity and approval workflow when accountability requires authenticated records. |
| Untrusted model responses | Accept strict UTF-8 JSON. Reject duplicate object fields, invalid response types, nonstandard JSON constants, or oversized responses. Structured claim and verifier schemas constrain what can reach the review flow. | A syntactically valid response can still make false claims. Exact matching and human review address different parts of that risk. |
| Excessive model execution or ambient credentials | Start the trusted executable with a fresh temporary working directory and a narrow environment, discard stderr, cap collected stdout at 64,000 bytes, and stop the direct runner process on timeout. | The local adapter is operator-trusted code. It runs with the current OS account's privileges. The runtime does not sandbox file access, network egress, or descendant processes. |
| Untrusted dashboard file or cross-origin access | Render values as text. Pin inline script and style content by digest and disallow network connections through the dashboard's content security policy. | Local artifact integrity and care in where review files are stored remain responsibilities of the operator. |
| CI supply-chain changes | The workflow fetches the exact event commit without supplying credentials or external action dependencies. It uses read-only repository permissions and synthetic fixtures. | Review changes to the runner image and workflow before merging. |

Run the built-in examples with locally installed and reviewed adapters. Keep working reports and release audit files in controlled storage. When you need stronger containment, run the adapter and model in an OS-managed environment with filesystem, process, and egress restrictions appropriate for the data. See [governance and privacy](docs/governance.md) for data profiles, ownership, and disclosure.

## Response and recovery

If you suspect unsafe output, keep the draft out of circulation and compare it with the approved SQL evidence. Reproduce the issue with a synthetic fixture where possible. If you suspect unauthorized execution or disclosure, pause model runs and exports, preserve relevant artifacts in controlled storage, and follow the steward's incident process. Report security issues privately to the authorized repository maintainer or organizational security team. Public issues can describe behavior using synthetic examples without attaching encounter records, review exports, or secrets.

Resume only after the owner has resolved the issue and verified the regression checks. Deterministic SQL review is available without model execution.

This project draws on the risk management concepts in the [NIST Generative AI Profile](https://nvlpubs.nist.gov/nistpubs/AI/NIST.AI.600-1.pdf) and the [GitHub Actions secure use reference](https://docs.github.com/en/actions/reference/security/secure-use).
