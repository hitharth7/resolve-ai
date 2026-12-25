# ResolveAI interview guide

Use the live database outage to explain the project. Show a failing gateway request, a database probe and the difference between an observed symptom and a probable cause. Follow with the synthetic scorecard and explain what it measures.

## Agent and orchestration

1. **What makes this an agent?** The provider chooses a diagnostic action, receives its output and can use that evidence to choose the next action.
2. **How does LangGraph store state?** A typed state carries an incident ID, the alert, evidence, hypotheses, trace and budget accounting across node transitions.
3. **Why use a single agent?** One state owner keeps evidence provenance explicit and avoids coordination overhead for this bounded investigation.
4. **What does conditional routing do?** It sends a validated action to the executor when budget remains and routes conclusions or failures to report generation.
5. **What is function calling here?** The model returns a structured action and typed arguments. Application code resolves it against an allowlist and invokes the matching Python function.
6. **Where is provider coupling?** Gemini implements the decision boundary. The deterministic provider implements the same decision contract.
7. **How do hypotheses evolve?** A decision can revise the candidate cause, its cited observations, its contradictions and its missing measurements at each step.
8. **When does the graph abstain?** It abstains when the selected cause lacks accepted direct support, the evidence contradicts it, or a blocking budget or provider failure occurs.
9. **What is an investigation budget?** It caps attempts, requests and elapsed time, with estimated token and cost limits.
10. **How do you avoid loops?** The trace identifies duplicates, counters bound attempts, and the graph has a recursion limit.
11. **Can a failed tool be retried?** The provider can choose a narrower valid argument or a different diagnostic within the remaining budget. Exact duplicate calls are rejected.
12. **What does a tool timeout guarantee?** The graph stops waiting by the deadline. A Python worker thread can still complete bounded read-only work.
13. **What persists between investigations?** The incident report and audit trace persist in PostgreSQL. Per-investigation state is recreated from a fresh window.

## Infrastructure and detection

14. **Why two PostgreSQL containers?** The outage target must be independent of the observations and incident store.
15. **What is the request correlation key?** Nginx generates an ID, forwards it, and the application attaches it to the response and structured event.
16. **What is actually live?** Requests, probe outcomes, process CPU/RSS, observed latency and application logs are measurements from running containers.
17. **What is synthetic?** Fault activation is operator-controlled and test feature rows are generated independently using seeded NumPy.
18. **How is throughput calculated?** Count recorded application requests in a fixed window and divide by its duration.
19. **What is a p95 latency?** It is the estimated 95th percentile of observed request durations within a window.
20. **Why treat missing as unknown?** Missing records do not establish normal service behavior. Imputation is restricted to the fitted detector path.
21. **How do static thresholds work?** The implementation compares aggregated signals against explicit limits and requires multiple requests for an application error-rate alert.
22. **How is the rolling Z-score computed?** Each value is compared with the mean and deviation of prior windows. Scale floors prevent near-zero variance from amplifying small noise.
23. **How does Isolation Forest work?** Random feature splits tend to isolate unusual observations with fewer partition steps.
24. **Why train only on healthy telemetry?** The objective is novelty detection against typical operation, so training excludes held-out labelled faults.
25. **How is time leakage prevented?** Rolling statistics are shifted by one window and Isolation Forest fits a separate healthy episode before scoring.
26. **Why did thresholds win this experiment?** Generated faults produced strong signals aligned with fixed thresholds. The experiment uses a simple fixture and small training data.
27. **What does a dependency edge mean?** The source service calls or depends on the destination service.
28. **How do you trace a cascade?** Traverse reverse edges for potential consumers and compare failure timestamps across related services.
29. **Can temporal correlation prove causality?** It can prioritize hypotheses. Concurrent independent faults or uneven sampling require additional evidence.
30. **What limits a CPU fault?** One bounded worker thread, an expiring lease and a one-CPU container limit.

## Retrieval, grounding and safety

31. **What is RAG in this system?** Relevant operational passages are retrieved and passed as evidence for the model to consult.
32. **What is an embedding?** It is a vector representation of text used here to rank semantically related passages.
33. **Why normalize embeddings?** Inner product between unit-length vectors is cosine similarity.
34. **How are notes ingested?** Parse headers, chunk paragraphs, attach document metadata, encode chunks and build a FAISS index.
35. **How does filtering work?** Select eligible service and document-kind metadata before ranking the corresponding vectors.
36. **How does the benchmark address leakage?** Ground truth stays in the evaluation runner. Operational notes are independently authored.
37. **What is an evidence registry?** It maps generated IDs to typed observations, service, timestamp, collector and optional document references.
38. **How do you reject a fabricated citation?** Check that its identifier exists and that the evidence carries the required typed signal.
39. **What is the limitation of the validator?** Typed checks cover supported observations. Semantic entailment for unrestricted natural-language claims requires a different evaluation.
40. **How can contradictory evidence affect the report?** Interleaved failed and successful database probes can block a probable database diagnosis and trigger escalation.
41. **What is prompt injection through logs?** Untrusted diagnostic text attempts to steer the model or acquire capabilities. The executor enforces the tool allowlist regardless of the string.
42. **What does human review authorize?** The current build requests review of recommendations. It exposes no executable remediation actions.
43. **Why separate the chaos runner?** An operator can reproduce a fault without giving the investigator tools or credentials to cause it.

## Evaluation and operations

44. **How do fixed context, RAG and the agent differ?** They share the initial alert. RAG adds retrieved notes, and the agent can query independent diagnostics.
45. **What is the benchmark unit?** Diagnosis is scored per episode, while detection is scored per observed time window.
46. **What is detection delay?** Time from the injected onset to the end of the first alerted window.
47. **How do you judge abstention?** The expected unknown label is compared with the reported cause on healthy, missing and ambiguous episodes.
48. **Why inspect counts as well as F1?** Counts expose false positive and false negative trade-offs and make denominator size visible.
49. **What does an ablation show?** It measures a change with a controlled component toggle. The mock dependency ablation showed no accuracy change.
50. **Why is zero citation failure insufficient?** Valid IDs do not by themselves establish claim entailment, and reports with no citations pass the membership check.
51. **How would you scale the execution path?** Queue investigation requests, partition telemetry by time and service, and add durable graph checkpoints keyed by incident.
52. **How would you handle provider outages?** Preserve diagnostic evidence, return a partial report with a reason, and retry externally under an explicit policy.
53. **What would you measure before production rollout?** Human-reviewed grounding, calibrated abstention, live fault coverage, access controls, and detector performance over representative traffic.
54. **How do you reproduce integration results?** Pin dependencies, run the local Compose script, and retain generated results with scenario, provider and observed statuses.
55. **How are quality and cost compared?** Replay paired episodes with different call budgets and report actual calls, diagnostic outcomes and latency. Use metered provider output for hosted token and cost comparisons.
