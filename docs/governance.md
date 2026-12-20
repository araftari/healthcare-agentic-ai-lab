# Governance and privacy

## Scope and accountability

The lab supports retrospective emergency department throughput analysis for research and education. Analysts can review aggregate evidence and challenge a draft. The lab has no clinical execution path. Review and release are separate decisions, with separate evidence.

| Role | Decision or responsibility | Evidence to keep locally |
| --- | --- | --- |
| Data steward | Authorize source access, purpose, storage location, and retention | Dataset version, access record, applicable data agreement |
| Analyst | Select the approved query, document limitations, and prepare a review | Local report, query version, cohort, exclusions |
| Quality reviewer | Approve, return, or correct the draft by comparing claims with SQL evidence | Dashboard decision linked to the exact report bytes |
| Privacy reviewer | Approve the intended recipient, scope, and release risk | Organizational privacy review reference and decision |
| Repository maintainer | Review code and policy changes and verify privacy regression checks | Git history, review approvals, test results |

The dashboard uses a declared reviewer reference and the release command records a supplied privacy review reference. Organizations establish reviewer identity, separation of duties, and authorization through their access and approval systems. Files are unsigned, and a digest associates artifacts without authenticating their source or author. Run the lab under appropriately restricted OS accounts and storage permissions.

## Data flow and safeguards

| Data or artifact | Runtime handling | Stewardship |
| --- | --- | --- |
| Source encounter CSV | The loader reads stay identifier, in-time, out-time, and disposition for validation and calculation. Identifiers and timestamps are excluded from model payloads and review artifacts. | Store locally under applicable source terms. Keep raw files out of GitHub, shared CI, and exported bundles. |
| Synthetic fixtures | Model runner allowed. Use the public code and fixtures for CI. | Label synthetic outcomes when reporting them. |
| Verified public PhysioNet demo | Match the known file bytes against the pinned source checksum. Model runner receives only aggregate evidence and structured draft claims. | Review any proposed disclosure separately. |
| Other CSVs, including credentialed data | Classified as restricted local. Deterministic analysis works. External model executables and the public release path are blocked. | Obtain applicable access and authorization, keep data and artifacts in the approved environment, and follow the source agreement. |
| Working report and analyst decision | Local artifacts. The dashboard has a network-denying content policy and exports a separate decision. | Keep files in controlled storage. Use opaque reviewer references and keep patient details out of annotations. |
| Reviewed public-demo aggregate | Fixed all-dispositions query. Recompute the evidence. Require a matching approval and privacy review reference. Suppress eligible groups with fewer than ten encounters and export only approved aggregate fields. | Check intended recipient and disclosure constraints using the organizational review record before transfer. |
| Release audit | New local file with policy and query versions, review references and SHA-256 digests for the report, decision and prepared release. The release command does not upload the artifact. | Keep the audit under controlled access with the original review artifacts. |

Working reports use a five-encounter group threshold. The public-demo export uses ten, excludes totals and hidden-group counts, and serves a fixed partition with no arbitrary filters. These project thresholds reduce exposure. They do not establish de-identification or eliminate inference across releases. Privacy review should consider small cohorts, outliers, repeated releases, and external linkage. The approval references recorded by the lab are evidence to review against the organization's decision records.

## HIPAA applicability

HIPAA applicability depends on the organization’s role and the data it handles. For a hospital deployment, determine which participants are covered entities or business associates and whether they create, receive, maintain, or transmit protected health information (PHI). [HHS guidance on covered entities and business associates](https://www.hhs.gov/hipaa/for-professionals/covered-entities/index.html)

**Public research workflow.** Use synthetic examples and the de-identified public MIMIC-IV-ED demo for exercises and demonstrations. Apply the dataset terms. The checksum verifies the demo file, and cohort suppression limits disclosure in project outputs. HIPAA de-identification requires meeting the Privacy Rule criteria for Safe Harbor or Expert Determination. Treat the repository controls as research safeguards and assess each new data source separately. [HHS guidance on de-identification](https://www.hhs.gov/hipaa/for-professionals/special-topics/de-identification/index.html)

**Hospital pilot involving electronic PHI (ePHI).** Before importing hospital records, have the deploying organization’s privacy and security teams review and authorize the proposed use. Record the decision alongside the data stewardship records described above.

1. Identify the approved purpose, the responsible organizations, and the fields needed for the analysis. Map where ePHI could appear across ingestion, databases, model prompts and responses, logs, review exports, and backups.
2. Confirm who can access each system and how the organization handles access review, audit logging, incident response, and retention. Include the full workflow in the organization’s security risk analysis. [HHS Security Rule](https://www.hhs.gov/hipaa/for-professionals/security/index.html)
3. Identify cloud, hosting, and model vendors that would handle ePHI on the organization’s behalf. If a vendor acts as a business associate, put the required Business Associate Agreement (BAA) in place before the vendor handles ePHI and verify that the intended use is permitted. [HHS cloud computing guidance](https://www.hhs.gov/hipaa/for-professionals/special-topics/health-information-technology/cloud-computing/index.html)

The deploying organization makes the HIPAA applicability and pilot approval decisions. The lab keeps restricted inputs on the deterministic local path and reserves the public release command for the verified public demo.

## Retention and incident handling

Before using organizational data, record the source and purpose, approved locations and recipients, access owner, retention and deletion trigger, and applicable hold requirements. Apply the approved schedule to inputs, working reports, decision files, and release audit records. Restrict access to the local directory even when a file only contains aggregates. The audit command creates a new file rather than overwriting an existing record. An export audit records preparation, while the organization records actual distribution and recipient.

If an unauthorized model invocation or disclosure is suspected, pause release, contain access through the approved incident process, preserve the original artifacts and digests under restricted access, and notify the responsible steward and privacy/security contacts. Verify the affected data, destinations, and control path before resuming. Treat a reference or decision mismatch as a new review requirement.

## Framework and source references

- **Govern** through documented ownership and approvals. **Map** the purpose, source agreement, and data flows. **Measure** factual accuracy and privacy controls through the verifier and governance tests. **Manage** through denial rules, escalation, and reviewed release. [NIST AI Risk Management Framework 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf)
- Use the [public MIMIC-IV-ED Demo](https://physionet.org/content/mimic-iv-ed-demo/2.2/) for the runnable example. Obtain individual credentialed access for the [full MIMIC-IV-ED dataset](https://physionet.org/content/mimic-iv-ed/2.2/) and consult the [PhysioNet guidance on data use with LLMs](https://physionet.org/news/post/llm-responsible-use/).
- Johnson A, Bulgarelli L, Pollard T, Celi LA, Horng S, Mark R. MIMIC-IV-ED Demo, v2.2. PhysioNet. [DOI](https://doi.org/10.13026/jzz5-vs76)
