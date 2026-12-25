from collections import Counter
from dataclasses import dataclass
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from backend.app.topology import topology
from anomaly_detection.features import features, threshold
from knowledge_base.index import retrieve

Service = Literal["gateway", "demo", "db"]


class Args(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service: Service = "demo"
    query: str = Field(default="", max_length=200)
    request_id: str | None = Field(default=None, pattern=r"^[a-f0-9]{32}$")


class Evidence(BaseModel):
    id: str
    service: Service
    timestamp: float
    tool: str
    data: dict
    signals: list[str] = Field(default_factory=list)
    document_refs: list[str] = Field(default_factory=list)


@dataclass
class Tools:
    samples: list[dict]
    events: list[dict]
    start: float
    end: float
    baseline: list[dict] | None = None
    allow_dependencies: bool = True
    allow_history: bool = True

    def catalog(self):
        catalog = {
            "get_service_health": "Telemetry availability and latest probe",
            "get_service_metrics": "Ten-second latency and resource windows",
            "search_logs": "Literal query over service events, empty query lists recent events",
            "get_error_distribution": "HTTP status and structured error counts",
            "check_database_connectivity": "Recent database probes",
            "get_service_dependencies": "Required services and temporal failure correlation",
            "correlate_request_trace": "Events with the supplied request_id",
            "retrieve_historical_incidents": "Semantic search for historical incident notes",
            "retrieve_operational_runbooks": "Semantic search for runbooks",
            "compare_against_healthy_baseline": "Compare selected signals with a curated baseline",
        }
        if not self.allow_dependencies:
            catalog.pop("get_service_dependencies")
        if not self.allow_history:
            catalog.pop("retrieve_historical_incidents")
        return catalog

    def execute(self, name, raw):
        if name not in self.catalog():
            raise ValueError("Tool is outside the diagnostic allowlist")
        args = Args.model_validate(raw)
        if name == "check_database_connectivity":
            args.service = "db"
        rows = [event for event in self.events if event["service"] == args.service]
        signals = []
        refs = []
        if name == "get_service_health":
            fields = {"demo": ("demo_reachable",), "db": ("database_ok",),
                      "gateway": ("gateway_status", "gateway_probe_error")}
            data = {key: next((row[key] for row in reversed(self.samples) if key in row), None)
                    for key in fields[args.service]}
            data["sample_count"] = len(self.samples)
        elif name == "get_service_metrics":
            series = features(self.samples, rows, self.start, self.end)
            columns = {"demo": ["cpu_pct", "rss_mib", "p95_ms", "error_rate", "rps"],
                       "db": ["db_failure"], "gateway": ["gateway_failure"]}
            data = {"windows": series[["end", "samples", *columns[args.service]]].tail(6)
                    .astype(object).where(lambda frame: frame.notna(), None).to_dict("records")}
            alarms = {key for _, row in series.tail(6).iterrows() for key in threshold(row)}
            if args.service == "demo":
                if "cpu_pct" in alarms:
                    signals.append("cpu_saturation")
                if "p95_ms" in alarms:
                    signals.append("latency")
        elif name == "search_logs":
            matches = [row for row in rows if not args.query or args.query.casefold() in str(row).casefold()]
            data = {"matched": len(matches), "events": matches[-12:]}
        elif name == "get_error_distribution":
            codes = Counter(str(row["status"]) for row in rows)
            errors = Counter(row["signal"] for row in rows if row.get("signal"))
            data = {"status_counts": dict(codes), "error_counts": dict(errors)}
            if args.service == "demo" and errors["application_operation_failed"] >= 2:
                signals.append("application_failure")
        elif name == "check_database_connectivity":
            checks = [{"timestamp": row["timestamp"], "ok": row["database_ok"]}
                      for row in self.samples if "database_ok" in row][-30:]
            data = {"checks": checks}
            failed = sum(not row["ok"] for row in checks)
            if failed >= 2:
                signals.append("database_connectivity")
                first_failure = next(i for i, row in enumerate(checks) if not row["ok"])
                last_failure = max(i for i, row in enumerate(checks) if not row["ok"])
                if sum(row["ok"] for row in checks[first_failure:last_failure]) >= 2:
                    signals.append("database_reachable")
            elif len(checks) >= 2 and not failed:
                signals.append("database_reachable")
        elif name == "get_service_dependencies":
            onset = {}
            for row in self.samples:
                if row.get("database_ok") is False:
                    onset.setdefault("db", row["timestamp"])
            for row in self.events:
                if row["status"] >= 500:
                    onset.setdefault(row["service"], row["timestamp"])
            data = {"requires": topology.reachable(args.service),
                    "consumers": topology.reachable(args.service, reverse=True),
                    "candidate_edges": topology.correlate(onset), "onset": onset}
        elif name == "correlate_request_trace":
            if args.request_id is None:
                raise ValueError("request_id is required")
            data = {"events": [row for row in self.events if row.get("request_id") == args.request_id][-20:]}
        elif name.startswith("retrieve_"):
            if not args.query.strip():
                raise ValueError("A retrieval query is required")
            kind = "history" if name == "retrieve_historical_incidents" else "runbook"
            docs = retrieve(args.query, kind, args.service)
            refs = [row["id"] for row in docs]
            data = {"documents": docs}
        else:
            baseline = self.baseline or []
            if not baseline:
                raise ValueError("No independently captured healthy baseline is configured")
            data = {"baseline_windows": len(baseline), "observed_windows": len(self.samples)}
            for field in ("cpu_pct", "rss_mib"):
                healthy = [row[field] for row in baseline if row.get(field) is not None]
                observed = [row[field] for row in self.samples if field in row]
                if healthy and observed:
                    data[field] = {"healthy_mean": sum(healthy) / len(healthy), "observed_mean": sum(observed) / len(observed)}
        return Evidence(id=uuid4().hex[:12], service=args.service, timestamp=self.end, tool=name,
                        data=data, signals=signals, document_refs=refs)
