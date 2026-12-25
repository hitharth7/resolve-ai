# Agent design

```mermaid
flowchart LR
  Alert --> Decide[Select next diagnostic or conclude]
  Decide -->|allowlisted call and budget| Tool[Collect typed evidence]
  Tool --> Decide
  Decide -->|conclusion, time, budget or failure| Report[Validate and render report]
  Report --> Review[Human review]
```

The graph carries the incident ID, alert context, evidence registry, tool trace, hypotheses and provider accounting. A provider returns a Pydantic decision with a tool name, arguments, hypotheses and an optional conclusion. The controller checks the name and argument schema before invoking an implementation. Duplicate calls consume a tool attempt and return a bounded diagnostic error.

The model can cite support and contradictions. The runtime accepts support only when the referenced evidence carries a typed signal matching that hypothesis. Currently it checks direct database counterevidence and rejects inconsistent database conclusions. It renders observed facts using templates, and keeps the cause marked as probable. Runbook references provide context. The registry does not provide arbitrary natural-language entailment, calibrated confidence, or proof of causation.

Tools share a frozen incident time window. A timeout bounds how long the graph waits for a tool. An underlying Python worker thread may continue to completion, so current tools avoid side effects and use bounded inputs. The JSON input-size guard and configured blended price are estimates. Provider token usage is recorded when available. Review and remediation remain separate from execution.

Gemini is the default provider. The local mock uses typed observations and simple rules so tests can reproduce outcomes. A mock run cannot establish live-model quality.

API references for [LangGraph conditional routing](https://reference.langchain.com/python/langgraph/graph/state/StateGraph/add_conditional_edges) and [Gemini structured outputs](https://ai.google.dev/gemini-api/docs/structured-output).

The configurable default is Gemini 3.5 Flash-Lite, which supports structured output. [Gemini model documentation](https://ai.google.dev/gemini-api/docs/models/gemini-3.5-flash-lite)
