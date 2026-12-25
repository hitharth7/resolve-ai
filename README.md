# ResolveAI

ResolveAI is a local incident investigation lab for testing how a diagnostic agent responds to real service failures. An operator can reproduce a PostgreSQL outage, CPU saturation, HTTP 500 spike or backend delay, then inspect the agent’s hypotheses, tool calls and evidence.

SRE teams can use the same pattern to attach logs and measurements to incident decisions, keep diagnostic access constrained, and compare an agent with simpler baselines before deployment.

## Run the lab

Use Python 3.11+, Docker Compose and Node 22.

```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
LLM_PROVIDER=mock docker compose up -d --build
curl -fsS http://127.0.0.1:8090/health
npm --prefix frontend ci
npm --prefix frontend run dev
```

Open the Vite URL shown in the terminal. The demo gateway runs on port 8080 and the investigation API on 8090. Let the collector collect several samples before starting an investigation. The explicit mock mode demonstrates the workflow and guardrails offline.

For Gemini, copy `.env.example` to `.env`, fill in the key, and run `docker compose up -d --build` without the inline mock override. The demo lab token defaults to `local-demo-change-me` and may be changed in `.env`. A custom token also needs to be exported to the host scenario scripts.

## Demonstrate and test

```sh
python -m scripts.load --seconds 90
# Second terminal
python -m chaos_lab.run errors --seconds 35
# While the fault is active
curl -fsS -X POST http://127.0.0.1:8090/incidents/investigate \
  -H 'Content-Type: application/json' -d '{"window_seconds":10}'
```

Use `make test` for the deterministic suite, `make live` for measured Docker investigations, and `make bench` for synthetic benchmark reproduction. Start with [the demo script](docs/DEMO_SCRIPT.md).

## Architecture

```mermaid
flowchart LR
  Generator --> Nginx --> App[Demo API] --> DB[(Demo PostgreSQL)]
  Collector --> App
  Collector --> Nginx
  Collector --> Store[(Telemetry PostgreSQL)]
  Agent[ResolveAI LangGraph] --> Store
  Dashboard --> Agent
```

The dependency graph and measurement architecture are documented in [Architecture](docs/ARCHITECTURE.md). The [agent graph](docs/AGENT_DESIGN.md) covers structured decisions, hypotheses, independent citation validation and budget-aware routing. The separate [security notes](docs/SECURITY.md) explain local fault controls and model trust boundaries.

Measured data include application process CPU and resident memory, application latency/status/throughput, Nginx probe status and latency, DB connectivity probes and correlated structured request events. Container CPU percentage is represented by process CPU relative to one core. Memory is process RSS. Gateway metrics are active probe observations, while application logs include actual traffic through app routes. Faults and load are artificial, but the effects recorded by Compose are measured. Benchmark fixtures and the authored historical example are explicitly synthetic.

Run `python -m scripts.capture_baseline` after two minutes of verified healthy traffic to enable comparison with an observed baseline. Investigation uses only captured windows that predate its selected incident window.

## Semantic retrieval

Install `knowledge_base/requirements.txt` and run `make rag` to embed independent operational notes and build the FAISS index. Then run `docker compose -f docker-compose.yml -f compose.rag.yml up -d --build`. The retrieval tool uses the cached encoder and passage metadata to constrain scoring by service and document kind. The optional image build includes the retrieval dependencies.

## Results and scope

The [live Docker check](evaluation/live_results.json) detected, diagnosed and verified recovery for all three tested faults using the offline mock provider. The measured run observed 119 HTTP 503s during the database outage and 162 HTTP 500s during the application fault. The CPU workload crossed the utilization threshold and returned HTTP 200 throughout that run.

The recorded [benchmark report](evaluation/results.json) records 40 synthetic mock-provider runs. Static thresholds reached 1.000 F1 on this fixture, versus 0.655 for Isolation Forest and 0.362 for rolling Z-score. The evidence-enriched mock workflow scored 100% at a three-call budget, versus 62.5% for its fixed-context baseline. See [methodology and limitations](docs/EVALUATION.md).

The MVP uses manual investigation triggers and localhost operator review. Automatic remediation, multi-fault causal inference, additional fault mechanisms, live-model scoring without credentials, and comprehensive live detector calibration remain extensions. The UI is a local Vite dashboard. See the [interview guide](docs/INTERVIEW_GUIDE.md) for design trade-offs and technical questions.
