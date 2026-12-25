# Project progress

- Started from an empty workspace. Host tools observed include Python 3.13.3, Node 22.14.0 and Compose 5.1.4.
- Wrote the architecture and implementation sequence before building the services.
- The Docker socket requires elevated access in this workspace. No live model key was present in the shell environment.

## Verification

- Validated the Compose configuration and built the Docker images.
- Fixed a LangGraph state-key collision caught by the first test run. `.venv/bin/python -m pytest -q --tb=short` then passed all 11 tests.
- `npm ci` dependencies are recorded in the lockfile. `npm run build` passed TypeScript and generated the dashboard assets. Vite warned about the chart bundle size.
- `.venv/bin/python -m evaluation.benchmark --runs 40` wrote the synthetic mock-provider results. Static thresholds scored 1.000 F1, rolling Z-score 0.362 and Isolation Forest 0.655.
- `.venv/bin/python -m scripts.live_check` verified database connectivity failure, CPU saturation and HTTP 500s against live Compose services, each with detection, four diagnostic actions, the expected probable cause and HTTP recovery. Results are in `evaluation/live_results.json`. The initial invocation raced API startup and was retried after startup.
- Gemini live-model verification remains blocked by missing credentials. Comprehensive live-model attribution, full ablation coverage and additional lab fault modes remain open.
- Installed Sentence Transformers and FAISS on the host. Loading FAISS before the encoder caused a native crash on this Apple Silicon environment. Reversed the import order, built seven indexed passages, and ran the RAG arm of the 40-episode benchmark. The mock reported 62.5% for both fixed-context and RAG variants.
- Added a healthy-baseline capture command that requires observed, threshold-clean windows. Investigation excludes captured windows that overlap the incident.
- Added deterministic tests for provider schema constraints, unavailable credentials and exhausted token budgets. The test suite now has 13 passing cases.
- Vite served the dashboard and proxied the service list and both benchmark reports against Compose. A lab request without a token returned HTTP 403.
- Re-ran the three Docker faults with a stronger recovery check. Every recovered window contained fresh telemetry, crossed no alert threshold, and returned HTTP 200 through Nginx.
- Updated the configurable Gemini default to Gemini 3.5 Flash-Lite using Google's model lifecycle and structured-output documentation. No hosted requests were made.
