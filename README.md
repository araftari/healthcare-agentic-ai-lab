# Healthcare Agentic AI Lab

An offline research prototype for retrospective emergency department throughput review. It calculates median recorded ED stay duration by disposition and produces structured claims for a hospital quality analyst to review. It does not make patient-care decisions or write to a clinical system.

## Quickstart

Use Python 3.11 or newer. The core workflow has no external Python dependencies.

```sh
python -m unittest discover -s tests -v
python -m edlab review --synthetic
python -m edlab benchmark --synthetic
```

### Run on real ED encounters

The [PhysioNet MIMIC-IV-ED Demo v2.2](https://physionet.org/content/mimic-iv-ed-demo/2.2/) contains real de-identified ED records for a subset of 100 patients. Download the source separately.

```sh
mkdir -p data
curl -fL https://physionet.org/files/mimic-iv-ed-demo/2.2/ed/edstays.csv.gz -o data/edstays.csv.gz
python -m edlab review --csv data/edstays.csv.gz --dataset-version MIMIC-IV-ED-demo-2.2
python -m edlab benchmark --csv data/edstays.csv.gz --dataset-version MIMIC-IV-ED-demo-2.2 --trials 5
```

Add `--disposition HOME` to a review to select a cohort. Duration is recorded ED out-time minus in-time, in minutes. The loader excludes all rows sharing a duplicate stay identifier, missing identifiers, and invalid or reversed timestamps. The report suppresses groups with fewer than five usable encounters. This threshold is a demonstration policy and does not establish anonymization or authorization to release results.

### Compare the workflows

| Mode | Workflow |
| --- | --- |
| `sql` | Approved SQL and deterministic claims template |
| `single` | Approved SQL and one reporting agent |
| `multi` | Validated cohort, approved SQL, aggregate quality checks, reporting agent, separate verification call, and deterministic claim check |
| `multi-no-verifier` | Multi-agent workflow with the verification call and deterministic claim comparison removed |

All modes share the same read-only query and cohort definitions. The verifier receives aggregates only. Every valid draft stays pending human review. CLI states expose failed generation, failed verification, or insufficient evidence.

### Enable model-backed agents

By default the agents use deterministic replay, which exercises the workflow without an LLM. For model-backed results, run a local model using a trusted executable. The included [Ollama adapter](examples/ollama_runner.py) connects only to the local server and sends JSON to its [generate endpoint](https://docs.ollama.com/api/generate). Install and start Ollama and install a local model first. Use an offline sandbox and disable network egress when handling credentialed data. The host is responsible for isolation of model processes and endpoints.

```sh
export EDLAB_OLLAMA_MODEL=your-installed-local-tag
chmod +x examples/ollama_runner.py
python -m edlab benchmark --synthetic --model-command ./examples/ollama_runner.py
```

A custom executable reads one JSON object from stdin with `role`, `instruction`, and `input`. It writes a claims array for `report` or an object containing boolean `accept` for `verify`. Run model comparisons with the same model version and settings. Keep prompts and inputs isolated between roles. A separate verification call using the same model is susceptible to correlated errors.

### Reproduce the local llama.cpp benchmark

Start a CPU-only llama.cpp server with a locally downloaded Qwen2.5-0.5B-Instruct Q4_K_M GGUF. The adapter talks to the server on loopback. For the v0.1 run, use the adapter at commit 0a118d4. The current adapter uses schema-constrained JSON generation.

```sh
llama-server -m /path/to/qwen2.5-0.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 18881 -c 2048 -t 6
```

With the server running in a separate terminal:

```sh
chmod +x examples/llamacpp_runner.py
python -m edlab benchmark --csv data/edstays.csv.gz --dataset-version MIMIC-IV-ED-demo-2.2 --model-command ./examples/llamacpp_runner.py
```

Read the [release benchmark](docs/benchmark.md) and [data and governance notes](docs/governance.md) before extending the study.

## Review a report in the dashboard

```sh
mkdir -p runs
python -m edlab review --synthetic > runs/review.json
```

Open `dashboard/index.html` in a current browser and select `runs/review.json`. The dashboard reads the file locally and exports a separate decision record with the source report's SHA-256, decision, reason, and elapsed review time. Record corrections in the reason field. To rerun a corrected analysis, generate a fresh report and review it independently. This dashboard is for a single analyst working locally. Decision exports do not attest to reviewer identity.

## Evaluate the verifier independently
See the [v0.2 evaluation results](docs/evaluation-v0.2.md).

```sh
python -m edlab verify-benchmark
python -m edlab verify-benchmark --model-command ./examples/llamacpp_runner.py --model-label Qwen2.5-0.5B-Instruct-Q4_K_M
```

The second command requires a running local llama.cpp server. This track evaluates acceptance and rejection on adjudicated synthetic drafts without depending on the reporting agent. The end-to-end benchmark records each cohort outcome and each attempted model call's latency. The schema-constrained adapter controls response shape. Exact comparisons with SQL evidence still control the multi-agent draft gate.

## Governance and privacy controls

For hospital pilots or workflows involving PHI, see [HIPAA applicability](docs/governance.md#hipaa-applicability).

The lab permits model execution for synthetic fixtures and the byte-verified public demo. Other CSVs can be processed locally with deterministic analysis. Release is available only for a reviewed all-dispositions report from the verified public demo. See the [governance and privacy guide](docs/governance.md) for responsibilities, records, restrictions, and incident handling.

Generate a new public-demo working report and review it in the dashboard. Save the approval JSON to `runs/decision.json`. After obtaining an organizational privacy review reference, prepare an aggregate export and a separate local audit record:

```sh
mkdir -p runs
python -m edlab review --csv data/edstays.csv.gz --dataset-version MIMIC-IV-ED-demo-2.2 --mode sql > runs/demo-review.json
# Open runs/demo-review.json in the local dashboard and save the approved decision as runs/decision.json.
python -m edlab release --csv data/edstays.csv.gz --dataset-version MIMIC-IV-ED-demo-2.2 \
  --report runs/demo-review.json --decision runs/decision.json \
  --privacy-review-ref your-organization-review-id --audit runs/release-audit.json > runs/released-aggregate.json
```

Use the release file only after the command exits successfully. Keep the audit file and review notes local. The export includes no reviewer references, notes, raw records, excluded-row counts, or suppressed cohort counts. Older review files can be opened for inspection. Regenerate them under the current policy before approval and release.

## Safety and security

Working reviews require exact agreement with the SQL evidence in both single-agent and multi-agent modes. The verifier ablation runs only in the research benchmark. Current releases require a fresh report under the current safety policy. The local runner limits response size and run time, and the dashboard disallows network connections. See the [security and safety guide](SECURITY.md) for the threat model, operating boundaries, and incident response.
