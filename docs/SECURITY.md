# Local trust boundaries

The Compose lab publishes ports on loopback. Public demo routes are explicitly listed in Nginx. Its default route returns 404. Direct demo access exposes telemetry and the token-checked development fault lease on loopback. Treat the checked-in lab token and database passwords as development defaults.

The investigator receives a frozen telemetry window and an allowlisted tool registry. It has no arbitrary URLs, shell tool, Docker socket, fault token or scenario input. SQL values use bound parameters. The scenario runner calls Docker only from the host with a fixed Compose file and fixed service name. Demo CPU is bounded by a one-CPU limit and a lease. Database recovery runs in a finally block. A forced host interruption can require manual recovery with `docker compose start db`.

Logs and retrieved passages are untrusted. Instructions are separated in the Gemini request and the application validates every requested tool and argument outside the model. Tool authorization remains enforced if a malicious string changes model behavior. The included adversarial-provider test forces such a request and verifies rejection. Model output is never interpreted as a shell action.

This is a single-user local lab. Production deployment would require identity, authorization, secret management, database role separation, audit retention and a review of which telemetry may be sent to a hosted model.
