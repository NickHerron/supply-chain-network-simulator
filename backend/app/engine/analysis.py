"""Single-point-of-failure and alternate-route analysis.

A disconnecting node is a firm whose removal leaves at least one customer with
no directed path from any remaining supplier. Alternate routes are simple
supplier-to-customer paths whose feasible capacity is the minimum residual
capacity of the firms and lanes on that path. Edges are not treated as equal.
"""

from __future__ import annotations

from typing import Any

import networkx as nx

from ..domain.graph import build_digraph
from ..domain.models import Network
from .disruptions import Disruption, apply_disruptions
from .simulate import allocate_flow, enumerate_source_paths


def analyze_network(
    network: Network,
    disruptions: list[Disruption] | None = None,
) -> dict[str, Any]:
    disruptions = disruptions or []
    working = apply_disruptions(network, disruptions) if disruptions else network
    disconnecting = disconnecting_nodes(working)
    routes = alternate_routes(working)
    flow = allocate_flow(working)
    return {
        "disconnecting_nodes": disconnecting,
        "disconnecting_node_ids": [item["entity_id"] for item in disconnecting],
        "alternate_routes": routes,
        "metrics": {
            **flow["metrics"],
            "disconnecting_node_count": len(disconnecting),
            "customers_with_alternate_routes": sum(
                1 for item in routes if item["route_count"] > 1
            ),
            "customers_without_route": sum(1 for item in routes if item["route_count"] == 0),
        },
        "assumptions": {
            "single_point_of_failure": (
                "A firm is a single point of failure when removing it disconnects "
                "at least one customer from every remaining supplier."
            ),
            "alternate_route": (
                "A route is a directed supplier-to-customer path. Its capacity is "
                "the minimum of lane capacities and intermediate firm capacities."
            ),
            "model": "teaching model, not real-world supply optimization",
        },
    }


def disconnecting_nodes(network: Network) -> list[dict[str, Any]]:
    graph = build_digraph(network, validate=False)
    customers = [
        node_id
        for node_id, data in graph.nodes(data=True)
        if data.get("entity_type") == "customer"
    ]
    suppliers = [
        node_id
        for node_id, data in graph.nodes(data=True)
        if data.get("entity_type") == "supplier"
    ]
    baseline = {
        customer: _reachable_from_any_supplier(graph, suppliers, customer)
        for customer in customers
    }
    findings: list[dict[str, Any]] = []
    for node_id, data in graph.nodes(data=True):
        if data.get("entity_type") == "customer":
            continue
        reduced = graph.copy()
        reduced.remove_node(node_id)
        remaining_suppliers = [supplier for supplier in suppliers if supplier != node_id]
        cut_customers = []
        for customer in customers:
            if not baseline[customer]:
                continue
            if not _reachable_from_any_supplier(reduced, remaining_suppliers, customer):
                cut_customers.append(
                    {
                        "customer_id": customer,
                        "name": graph.nodes[customer].get("name"),
                    }
                )
        if cut_customers:
            findings.append(
                {
                    "entity_id": node_id,
                    "name": data.get("name"),
                    "entity_type": data.get("entity_type"),
                    "region": data.get("region"),
                    "disconnected_customers": cut_customers,
                }
            )
    findings.sort(key=lambda item: (-len(item["disconnected_customers"]), item["name"] or ""))
    return findings


def alternate_routes(network: Network) -> list[dict[str, Any]]:
    graph = build_digraph(network, validate=False)
    results: list[dict[str, Any]] = []
    for node_id, data in graph.nodes(data=True):
        if data.get("entity_type") != "customer":
            continue
        paths = enumerate_source_paths(network, node_id)
        tolerance = data.get("tolerance_days")
        route_rows = []
        for path in paths:
            on_time = tolerance is None or path.lead_time_days <= int(tolerance)
            route_rows.append(
                {
                    **path.to_dict(),
                    "on_time": on_time,
                    "supplier_name": graph.nodes[path.supplier_id].get("name"),
                    "node_names": [graph.nodes[item].get("name") for item in path.node_ids],
                }
            )
        results.append(
            {
                "customer_id": node_id,
                "name": data.get("name"),
                "demand": data.get("demand"),
                "tolerance_days": tolerance,
                "route_count": len(route_rows),
                "on_time_route_count": sum(1 for item in route_rows if item["on_time"]),
                "routes": route_rows,
            }
        )
    return results


def _reachable_from_any_supplier(
    graph: nx.DiGraph, suppliers: list[str], customer: str
) -> bool:
    if customer not in graph:
        return False
    return any(
        supplier in graph and nx.has_path(graph, supplier, customer) for supplier in suppliers
    )
