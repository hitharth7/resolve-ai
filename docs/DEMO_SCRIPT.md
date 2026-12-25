# Interview demo

1. Install dependencies and start the Compose lab using the README. Start the Vite dashboard.
2. Run `python -m scripts.load --seconds 90`. Observe measured process CPU, request p95 and service health on Infrastructure.
3. In a second terminal run `python -m chaos_lab.run database --seconds 35`. After ten seconds, inspect the alert and start an investigation. Use a 10-second window if calling the API while the fault is active.
4. Read the database probe evidence, compare it with application and gateway observations and locate the probable cause in the report. Check the incident timeline for individual tool outputs.
5. Wait for the scenario runner to restore the database. Verify recovery with `curl -fsS http://127.0.0.1:8080/orders`.
6. Repeat with `cpu` or `errors`, or run `make live` for a scripted repeatable check. The lab tab also supports token-protected application leases.
7. Compare the detector and tool budget results in Evaluation. Explain the difference between synthetic experiments and live measurements.
