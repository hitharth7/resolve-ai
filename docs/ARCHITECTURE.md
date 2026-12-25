# ResolveAI architecture

```mermaid
flowchart LR
  Load --> Nginx --> API[Demo FastAPI] --> PG[(PostgreSQL)]
  Collector -->|sample| API
  Collector -->|probe| Nginx
  Collector -->|write| Store[(Telemetry PostgreSQL)]
  ResolveAI -->|read| Store
  Dashboard --> ResolveAI
  Operator -->|local bounded controls| API
```

The demo and telemetry databases run in separate containers so stopping the demo database leaves the investigation records available. The demo service records actual requests and samples process resource use. A separate collector probes the public path and persists measurements and application logs. Lab controls use an isolated local interface with expiring fault leases. The investigation process has no Docker socket or lab credentials.

## Implementation sequence

1. Build the Compose lab, request generator, and timed database, CPU and HTTP error faults.
2. Extract chronological features, implement independent detector baselines and validate the dependency topology.
3. Implement an allowlisted diagnostic registry and a bounded LangGraph loop with a configurable live model and explicit test provider.
4. Represent competing hypotheses and validate citations and directly attributable observations before report generation.
5. Ingest independently authored operating notes into a semantic index.
6. Compare fixed context, retrieval and iterative investigation using paired held-out runs.
7. Wire the dashboard to persisted metrics, investigations and measured evaluation results.
8. Verify Compose, deterministic tests and recovery, then record remaining experiment limitations.
