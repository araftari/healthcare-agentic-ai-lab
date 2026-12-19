# Data and governance

- **Intended use.** Retrospective quality improvement research and education. A human analyst is responsible for interpretation and approval.
- **Data access.** Use the public demo for instruction. Obtain individual credentialed access before analyzing the [full MIMIC-IV-ED dataset](https://physionet.org/content/mimic-iv-ed/2.2/). Follow the applicable data use agreement and [PhysioNet guidance on LLMs](https://physionet.org/news/post/llm-responsible-use/).
- **Storage and model boundary.** Keep source files and run outputs outside version control. The provided model interface receives aggregate evidence and claim drafts. Treat these as local artifacts pending disclosure review, particularly when using credentialed data. Use an authorized offline environment with restricted network egress for that mode.
- **Availability and interpretation.** Model errors leave the workflow without an approved draft. Shifted dates support within-stay duration analysis. Comparisons across dispositions are descriptive, and difference in median duration may reflect differences in case mix or workflow. The demo represents a single center and does not establish deployment readiness.
- **Data citation.** Johnson A, Bulgarelli L, Pollard T, Celi LA, Horng S, Mark R. MIMIC-IV-ED Demo, v2.2. PhysioNet. https://doi.org/10.13026/jzz5-vs76

## Reviewer workspace

Open the dashboard locally with an aggregate review JSON file. It makes no network requests. The decision export links to the imported report by a file digest and records the review time and reason. Keep the input and the export under the same access controls. Use the original report and the separate decision record together during an audit. The file digest associates the two artifacts and does not authenticate the reviewer or certify the report source.
