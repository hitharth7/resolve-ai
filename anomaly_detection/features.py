import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

FEATURES = ["cpu_pct", "rss_mib", "p95_ms", "error_rate", "rps", "db_failure",
            "demo_failure", "gateway_failure", "latency_mean", "cpu_variance", "error_delta"]


def features(samples, events, start, end, seconds=10):
    rows = []
    previous_error = None
    while start + seconds <= end:
        stop = start + seconds
        metrics = [s for s in samples if start <= s["timestamp"] < stop]
        requests = [e for e in events if start <= e["timestamp"] < stop and e["service"] == "demo"]
        cpu = [s["cpu_pct"] for s in metrics if "cpu_pct" in s]
        memory = [s["rss_mib"] for s in metrics if "rss_mib" in s]
        db = [not s["database_ok"] for s in metrics if "database_ok" in s]
        demo = [not s["demo_reachable"] for s in metrics if "demo_reachable" in s]
        gateway = [s.get("gateway_probe_error", False) or s.get("gateway_status", 0) >= 500
                   for s in metrics if "gateway_status" in s or "gateway_probe_error" in s]
        latency = [e["latency_ms"] for e in requests]
        error = sum(e["status"] >= 500 for e in requests) / len(requests) if requests else np.nan
        rows.append({
            "end": stop, "samples": len(metrics), "requests": len(requests),
            "cpu_pct": np.mean(cpu) if cpu else np.nan,
            "rss_mib": np.mean(memory) if memory else np.nan,
            "p95_ms": np.percentile(latency, 95) if latency else np.nan,
            "error_rate": error, "rps": len(requests)/seconds if metrics else np.nan,
            "db_failure": np.mean(db) if db else np.nan,
            "demo_failure": np.mean(demo) if demo else np.nan,
            "gateway_failure": np.mean(gateway) if gateway else np.nan,
            "latency_mean": np.mean(latency) if latency else np.nan,
            "cpu_variance": np.var(cpu) if len(cpu) >= 2 else np.nan,
            "error_delta": error - previous_error if previous_error is not None else np.nan,
        })
        previous_error = error
        start = stop
    return pd.DataFrame(rows, columns=["end", "samples", "requests", *FEATURES])


def threshold(row):
    limits = {"cpu_pct": 70, "rss_mib": 160, "p95_ms": 400, "db_failure": .4,
              "demo_failure": .4, "gateway_failure": .4, "error_rate": .2}
    return [key for key, limit in limits.items()
            if row[key] >= limit and (key != "error_rate" or row["requests"] >= 3)]


def rolling_z(frame, window=12):
    values = frame[FEATURES]
    history = values.shift(1).rolling(window, min_periods=5)
    floors = pd.Series(dict(zip(FEATURES, [5, 3, 20, .05, .5, .1, .1, .1, 20, 10, .05])))
    z = (values - history.mean()).abs() / history.std().clip(lower=floors, axis=1)
    return z.gt(3).any(axis=1) & frame["samples"].gt(0)


def isolation_predict(healthy, test):
    usable = healthy.loc[healthy["samples"].gt(0), FEATURES]
    if len(usable) < 10:
        raise ValueError("At least 10 observed healthy windows are required")
    medians = usable.median().fillna(0)
    train = usable.fillna(medians)
    forest = IsolationForest(random_state=24, contamination="auto").fit(train)
    labels = pd.Series(False, index=test.index)
    observed = test["samples"].gt(0)
    if observed.any():
        labels.loc[observed] = forest.predict(test.loc[observed, FEATURES].fillna(medians)) == -1
    return labels
