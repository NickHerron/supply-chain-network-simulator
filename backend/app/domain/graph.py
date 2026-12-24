"""NetworkX construction for a validated supply network."""

from __future__ import annotations

from typing import Any

import networkx as nx

from .models import DEFAULT_TOLERANCE_DAYS, Network
from .validation import disconnected_customers, validate_network


def build_digraph(network: Network, *, validate: bool = True) -> nx.DiGraph:
    if validate:
        validate_network(network, raise_on_error=True)

    graph = nx.DiGraph()
    for entity in network.entities:
        graph.add_node(
            entity.id,
            name=entity.name,
            entity_type=entity.entity_type,
            region=entity.region,
            capacity=entity.capacity,
            demand=entity.demand,
            tolerance_days=(
                entity.tolerance_days
                if entity.tolerance_days is not None
                else (DEFAULT_TOLERANCE_DAYS if entity.entity_type == "customer" else None)
            ),
            notes=entity.notes,
        )
    for relationship in network.relationships:
        graph.add_edge(
            relationship.source_id,
            relationship.target_id,
            id=relationship.id,
            capacity=relationship.capacity,
            lead_time_days=relationship.lead_time_days,
            unit_cost=relationship.unit_cost,
            reliability=relationship.reliability,
            commodity=relationship.commodity,
        )
    return graph


def network_summary(network: Network) -> dict[str, Any]:
    counts = {
        "supplier": 0,
        "manufacturer": 0,
        "distributor": 0,
        "customer": 0,
    }
    for entity in network.entities:
        counts[entity.entity_type] = counts.get(entity.entity_type, 0) + 1
    issues = validate_network(network)
    return {
        "entity_count": len(network.entities),
        "relationship_count": len(network.relationships),
        "counts_by_type": counts,
        "total_demand": sum(
            entity.demand or 0
            for entity in network.entities
            if entity.entity_type == "customer"
        ),
        "disconnected_customers": disconnected_customers(network) if not issues else [],
        "valid": not issues,
        "issues": [issue.to_dict() for issue in issues],
    }
