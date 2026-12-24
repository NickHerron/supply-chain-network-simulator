"""Side-by-side comparison of two stored scenarios."""

from __future__ import annotations

from typing import Any

from .analysis import analyze_network
from .disruptions import Disruption
from .simulate import simulate_network
from ..domain.models import Network


METRIC_KEYS = (
    "unmet_demand",
    "service_level",
    "weighted_lead_time_days",
    "added_lead_time_days",
    "fulfilled_demand",
    "total_demand",
    "total_cost",
)


def compare_scenarios(
    left_network: Network,
    left_disruptions: list[Disruption],
    right_network: Network,
    right_disruptions: list[Disruption],
) -> dict[str, Any]:
    left_sim = simulate_network(left_network, left_disruptions)
    right_sim = simulate_network(right_network, right_disruptions)
    left_analysis = analyze_network(left_network, left_disruptions)
    right_analysis = analyze_network(right_network, right_disruptions)
    deltas = {}
    for key in METRIC_KEYS:
        left_value = left_sim["metrics"].get(key)
        right_value = right_sim["metrics"].get(key)
        if isinstance(left_value, (int, float)) and isinstance(right_value, (int, float)):
            deltas[key] = round(right_value - left_value, 4)
        else:
            deltas[key] = None
    deltas["disconnecting_node_count"] = (
        right_analysis["metrics"]["disconnecting_node_count"]
        - left_analysis["metrics"]["disconnecting_node_count"]
    )
    return {
        "left": {
            "simulation": left_sim,
            "analysis": left_analysis,
        },
        "right": {
            "simulation": right_sim,
            "analysis": right_analysis,
        },
        "deltas": deltas,
        "assumptions": {
            "delta": "Right minus left. A lower unmet demand and a higher service level are better on this teaching model.",
            "model": "teaching model, not real-world supply optimization",
        },
    }
