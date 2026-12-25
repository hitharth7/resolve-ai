runbook|db|connectivity
# Connection triage
Sample repeated connection attempts and compare outcomes for routes that require storage and routes that can respond without it. A passing process liveness probe can coexist with an unavailable dependency.

Check database process health, service discovery and connection capacity. Escalate if the evidence cannot distinguish those mechanisms. Avoid changing credentials while the connection failure is unexplained.
