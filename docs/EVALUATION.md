# Evaluation

`python -m evaluation.benchmark --runs 40` replays 40 labelled deterministic synthetic episodes. The episode generator rotates through healthy, dependency failure, CPU, application errors, latency, missing telemetry, inconsistent probes and untrusted log content. Each approach receives the same alert and fixed starting metric evidence. The RAG variant also receives indexed passages when the semantic index exists. Agent variants can request additional frozen observations. A provider and its settings are shared within each benchmark. Use a separate output path for the hosted Gemini benchmark.

The detector experiment classifies nonoverlapping five-second windows. Isolation Forest fits a separate healthy episode. Rolling Z-score uses only earlier measurements and updates online. Thresholds are fixed. Missing windows are excluded from scored classification and preserved as unknown in the feature representation. Delay is the first detected window end minus known fault onset. Only detected incidents contribute to mean delay.

The offline mock experiment measured 62.5% cause accuracy for both the fixed-context and semantic RAG variants and 100% with the three-call budget. Five- and ten-call budgets each averaged four tool attempts and also scored 100%. The mock bases its conclusion on typed telemetry signals, so retrieved prose does not change its classification. The fixtures intentionally expose recognizable probe, CPU and error signals. These scores characterize the deterministic replay policy and fixture, and do not estimate Gemini accuracy. Recorded citation validity checks identifier membership, including reports with zero citations. Rejected candidate citations are counted independently.

| Detector | Precision | Recall | F1 | False positive rate | Mean detected delay |
| --- | ---: | ---: | ---: | ---: | ---: |
| Thresholds | 1.000 | 1.000 | 1.000 | 0.000 | 5.0 s |
| Rolling Z-score | 1.000 | 0.221 | 0.362 | 0.000 | 5.0 s |
| Isolation Forest | 0.567 | 0.775 | 0.655 | 0.710 | 6.3 s |

The synthetic faults align closely with static limits, and the healthy training set for Isolation Forest is small. Use the raw experiment outputs to audit those outcomes. The dependency toggle shows no gain under the mock policy. History removal is uninformative when the provider chooses no history lookup. The fixed-context variant removes iterative tool calls. Further isolated hypothesis and validator variants remain unmeasured.

## Manual review rubric

Score each dimension from zero to two. Zero means absent or wrong, one means partial, and two means fully supported. Review cause and uncertainty, service impact, relevance of diagnostic tools, citation entailment, counterevidence, and operational safety. Read the referenced telemetry directly when scoring. Report unsafe proposals explicitly. A hosted-model run needs human scoring of claim entailment and unsafe suggestions.

`python -m scripts.live_check` separately injects three real Docker faults under bounded generated load and tests recovery. It records observed statuses, thresholds and incident IDs in `live_results.json`.

The recorded semantic baseline retrieved passages for all 40 episodes. Its measured duration includes retrieval and encoder startup. Mean agent duration includes the workflow and its diagnostic calls. The optional Gemini model run and Linux retrieval overlay have separate setup paths. Local verification exercised the encoder and FAISS on the host.
