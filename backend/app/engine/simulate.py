"""Capacity-aware flow allocation for the teaching supply model.

The allocator enumerates simple supplier-to-customer paths on the directed
acyclic network, then repeatedly fills the cheapest feasible path. A path is
feasible only when every lane and firm on it still has residual capacity and
the path lead time is within the customer's tolerance. This is a classroom
heuristic, not a commercial optimizer.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import networkx as nx

from ..domain.graph import build_digraph
from ..domain.models import DEFAULT_TOLERANCE_DAYS, Network
from .disruptions import Disruption, apply_disruptions


@dataclass(frozen=True)
class SourcePath:
    customer_id: str
    supplier_id: str
    node_ids: tuple[str, ...]
    relationship_ids: tuple[str, ...]
    capacity: int
    lead_time_days: int
    unit_cost: float
    reliability: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "customer_id": self.customer_id,
            "supplier_id": self.supplier_id,
            "node_ids": list(self.node_ids),
            "relationship_ids": list(self.relationship_ids),
            "capacity": self.capacity,
            "lead_time_days": self.lead_time_days,
            "unit_cost": round(self.unit_cost, 4),
            "reliability": round(self.reliability, 4),
        }


def enumerate_source_paths(network: Network, customer_id: str | None = None) -> list[SourcePath]:
    graph = build_digraph(network, validate=False)
    suppliers = [
        node_id
        for node_id, data in graph.nodes(data=True)
        if data.get("entity_type") == "supplier" and (data.get("capacity") or 0) > 0
    ]
    customers = [
        node_id
        for node_id, data in graph.nodes(data=True)
        if data.get("entity_type") == "customer"
        and (customer_id is None or node_id == customer_id)
    ]
    paths: list[SourcePath] = []
    for customer in customers:
        for supplier in suppliers:
            if supplier not in graph or customer not in graph:
                continue
            if not nx.has_path(graph, supplier, customer):
                continue
            for node_path in nx.all_simple_paths(graph, supplier, customer, cutoff=8):
                paths.append(_path_from_nodes(graph, node_path, customer))
    paths.sort(key=lambda item: (item.unit_cost, item.lead_time_days, -item.capacity, item.supplier_id))
    return paths


def simulate_network(
    network: Network,
    disruptions: list[Disruption] | None = None,
) -> dict[str, Any]:
    disruptions = disruptions or []
    baseline = allocate_flow(network)
    disrupted_network = apply_disruptions(network, disruptions) if disruptions else network
    current = allocate_flow(disrupted_network)
    added_lead_time = None
    if baseline["metrics"]["fulfilled_demand"] and current["metrics"]["fulfilled_demand"]:
        added_lead_time = round(
            current["metrics"]["weighted_lead_time_days"]
            - baseline["metrics"]["weighted_lead_time_days"],
            3,
        )
    elif current["metrics"]["fulfilled_demand"] == 0 and baseline["metrics"]["fulfilled_demand"]:
        added_lead_time = None

    current["baseline"] = baseline["metrics"]
    current["metrics"]["added_lead_time_days"] = added_lead_time
    current["metrics"]["service_level_delta"] = round(
        current["metrics"]["service_level"] - baseline["metrics"]["service_level"],
        4,
    )
    current["disruptions"] = [item.to_dict() for item in disruptions]
    current["offline_entity_ids"] = [
        item.target_id
        for item in disruptions
        if item.kind == "disruption" and item.target_kind == "entity"
    ]
    current["offline_relationship_ids"] = [
        item.target_id
        for item in disruptions
        if item.kind == "disruption" and item.target_kind == "relationship"
    ]
    current["assumptions"] = {
        "allocation": "greedy cheapest feasible path, then shorter lead time",
        "capacity": "lane and firm capacities are residual units per planning period",
        "delay": "added lane days count toward path lead time; paths beyond customer tolerance cannot fill on-time demand",
        "shortage": "remaining capacity percent scales the targeted firm or lane",
        "disruption": "an offline firm or lane carries no flow",
        "model": "teaching model, not real-world supply optimization",
    }
    return current


def allocate_flow(network: Network) -> dict[str, Any]:
    graph = build_digraph(network, validate=False)
    node_residual = {
        node_id: (
            data.get("demand")
            if data.get("entity_type") == "customer"
            else (data.get("capacity") or 0)
        )
        for node_id, data in graph.nodes(data=True)
    }
    edge_residual = {
        (source, target): data["capacity"]
        for source, target, data in graph.edges(data=True)
    }
    remaining_demand = {
        node_id: int(data.get("demand") or 0)
        for node_id, data in graph.nodes(data=True)
        if data.get("entity_type") == "customer"
    }
    candidate_paths = enumerate_source_paths(network)
    allocations: list[dict[str, Any]] = []

    progressed = True
    while progressed:
        progressed = False
        best: tuple[tuple[float, int, float], SourcePath, int] | None = None
        for path in candidate_paths:
            demand_left = remaining_demand.get(path.customer_id, 0)
            if demand_left <= 0:
                continue
            tolerance = graph.nodes[path.customer_id].get("tolerance_days")
            if tolerance is None:
                tolerance = DEFAULT_TOLERANCE_DAYS
            if path.lead_time_days > int(tolerance):
                continue
            residual = _path_residual(path, node_residual, edge_residual)
            if residual <= 0:
                continue
            score = (path.unit_cost, path.lead_time_days, -path.reliability)
            if best is None or score < best[0]:
                best = (score, path, min(residual, demand_left))
        if best is None:
            break
        _score, path, quantity = best
        _consume(path, quantity, node_residual, edge_residual)
        remaining_demand[path.customer_id] -= quantity
        allocations.append(
            {
                **path.to_dict(),
                "quantity": quantity,
                "path_capacity_before_allocation": path.capacity,
            }
        )
        progressed = True

    customers = []
    total_demand = 0
    fulfilled = 0
    weighted_lead = 0.0
    total_cost = 0.0
    for node_id, data in graph.nodes(data=True):
        if data.get("entity_type") != "customer":
            continue
        demand = int(data.get("demand") or 0)
        unmet = remaining_demand.get(node_id, demand)
        filled = demand - unmet
        total_demand += demand
        fulfilled += filled
        customer_allocs = [item for item in allocations if item["customer_id"] == node_id]
        lead = (
            sum(item["lead_time_days"] * item["quantity"] for item in customer_allocs) / filled
            if filled
            else None
        )
        if filled and lead is not None:
            weighted_lead += lead * filled
        total_cost += sum(item["unit_cost"] * item["quantity"] for item in customer_allocs)
        customers.append(
            {
                "customer_id": node_id,
                "name": data.get("name"),
                "demand": demand,
                "fulfilled": filled,
                "unmet": unmet,
                "service_level": round(filled / demand, 4) if demand else 1.0,
                "weighted_lead_time_days": None if lead is None else round(lead, 3),
                "tolerance_days": data.get("tolerance_days") or DEFAULT_TOLERANCE_DAYS,
                "reachable": any(path.customer_id == node_id for path in candidate_paths),
            }
        )

    service_level = round(fulfilled / total_demand, 4) if total_demand else 1.0
    return {
        "metrics": {
            "total_demand": total_demand,
            "fulfilled_demand": fulfilled,
            "unmet_demand": total_demand - fulfilled,
            "service_level": service_level,
            "weighted_lead_time_days": round(weighted_lead / fulfilled, 3) if fulfilled else None,
            "added_lead_time_days": 0.0 if fulfilled else None,
            "total_cost": round(total_cost, 2),
            "allocation_count": len(allocations),
        },
        "customers": customers,
        "allocations": allocations,
        "feasible_paths": [path.to_dict() for path in candidate_paths],
    }


def _path_from_nodes(graph: nx.DiGraph, node_path: list[str], customer_id: str) -> SourcePath:
    relationship_ids: list[str] = []
    capacity = graph.nodes[node_path[0]].get("capacity") or 0
    lead_time = 0
    unit_cost = 0.0
    reliability = 1.0
    for index in range(len(node_path) - 1):
        source = node_path[index]
        target = node_path[index + 1]
        edge = graph[source][target]
        relationship_ids.append(edge["id"])
        capacity = min(capacity, edge["capacity"])
        lead_time += edge["lead_time_days"]
        unit_cost += edge["unit_cost"]
        reliability *= edge["reliability"]
        node_capacity = graph.nodes[target].get("capacity")
        if graph.nodes[target].get("entity_type") != "customer" and node_capacity is not None:
            capacity = min(capacity, node_capacity)
    return SourcePath(
        customer_id=customer_id,
        supplier_id=node_path[0],
        node_ids=tuple(node_path),
        relationship_ids=tuple(relationship_ids),
        capacity=int(capacity),
        lead_time_days=lead_time,
        unit_cost=unit_cost,
        reliability=reliability,
    )


def _path_residual(
    path: SourcePath,
    node_residual: dict[str, int],
    edge_residual: dict[tuple[str, str], int],
) -> int:
    residual = node_residual.get(path.supplier_id, 0)
    for index in range(len(path.node_ids) - 1):
        source = path.node_ids[index]
        target = path.node_ids[index + 1]
        residual = min(residual, edge_residual.get((source, target), 0))
        if target != path.customer_id:
            residual = min(residual, node_residual.get(target, 0))
    return max(0, int(residual))


def _consume(
    path: SourcePath,
    quantity: int,
    node_residual: dict[str, int],
    edge_residual: dict[tuple[str, str], int],
) -> None:
    node_residual[path.supplier_id] = node_residual.get(path.supplier_id, 0) - quantity
    for index in range(len(path.node_ids) - 1):
        source = path.node_ids[index]
        target = path.node_ids[index + 1]
        edge_residual[(source, target)] = edge_residual.get((source, target), 0) - quantity
        if target != path.customer_id:
            node_residual[target] = node_residual.get(target, 0) - quantity
