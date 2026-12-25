import json
from pathlib import Path

from pydantic import RootModel


class Topology(RootModel[dict[str, list[str]]]):
    def model_post_init(self, context):
        graph = self.root
        for service, links in graph.items():
            if len(set(links)) != len(links) or any(node not in graph for node in links):
                raise ValueError(f"Invalid dependencies for {service}")
            if service in self.reachable(service):
                raise ValueError(f"Cycle involving {service}")

    def reachable(self, service, reverse=False):
        graph = self.root
        if reverse:
            graph = {node: [parent for parent, children in graph.items() if node in children]
                     for node in graph}
        pending = list(graph[service])
        seen = set()
        while pending:
            node = pending.pop()
            if node not in seen:
                seen.add(node)
                pending.extend(graph[node])
        return sorted(seen)

    def correlate(self, onset):
        pairs = []
        for service, timestamp in onset.items():
            for dependency in self.reachable(service):
                if dependency in onset and 0 <= timestamp - onset[dependency] <= 30:
                    pairs.append({"dependency": dependency, "affected": service,
                                  "lag_seconds": round(timestamp - onset[dependency], 2)})
        return pairs


topology = Topology.model_validate(json.loads(Path(__file__).with_name("topology.json").read_text()))
