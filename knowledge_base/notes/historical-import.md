history|demo|requests
# Illustrative historical incident: invoice import
In this authored training example, an internal invoice importer began rejecting one client payload shape. Overall API health looked normal because affected requests were a small share of traffic. Grouping statuses by endpoint and tracing request identifiers identified the affected operation.

The incident was resolved through a reviewed parser fix. Preserve representative request IDs before changing the application. This example is fictional and is separate from the laboratory experiments.
