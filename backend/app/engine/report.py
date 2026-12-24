"""Markdown scenario report for local export."""

from __future__ import annotations

from typing import Any


def render_report(scenario: dict[str, Any], simulation: dict[str, Any], analysis: dict[str, Any]) -> str:
    metrics = simulation["metrics"]
    lines = [
        f"# Scenario report: {scenario['name']}",
        "",
        "Teaching model. These figures are classroom calculations on a directed supply graph.",
        "They are not a purchasing recommendation or a real-world optimization result.",
        "",
        f"- Description: {scenario.get('description') or 'None'}",
        f"- Firms: {scenario['summary']['entity_count']}",
        f"- Lanes: {scenario['summary']['relationship_count']}",
        f"- Stored events: {len(scenario.get('disruptions') or [])}",
        "",
        "## Resilience metrics",
        "",
        f"- Unmet demand: {metrics['unmet_demand']} units",
        f"- Service level: {metrics['service_level']}",
        f"- Fulfilled demand: {metrics['fulfilled_demand']} / {metrics['total_demand']} units",
        f"- Weighted lead time: {metrics['weighted_lead_time_days']} days",
        f"- Added lead time versus the undisrupted network: {metrics['added_lead_time_days']} days",
        f"- Disconnecting firms: {analysis['metrics']['disconnecting_node_count']}",
        "",
        "## Events",
        "",
    ]
    disruptions = scenario.get("disruptions") or []
    if not disruptions:
        lines.append("No delay, shortage, or disruption events are stored.")
    for event in disruptions:
        lines.append(
            f"- {event['kind']} on {event['target_kind']} {event['target_id']}"
            f" (extra days {event['extra_lead_time_days']},"
            f" remaining capacity {event['remaining_capacity_pct']}%)"
        )
    lines.extend(["", "## Single points of failure", ""])
    if not analysis["disconnecting_nodes"]:
        lines.append("No firm currently disconnects a reachable customer.")
    for node in analysis["disconnecting_nodes"]:
        cut = ", ".join(item["name"] for item in node["disconnected_customers"])
        lines.append(f"- {node['name']} ({node['entity_type']}) disconnects {cut}")
    lines.extend(["", "## Alternate sourcing routes", ""])
    for customer in analysis["alternate_routes"]:
        lines.append(f"### {customer['name']}")
        if not customer["routes"]:
            lines.append("No supplier path remains.")
        for route in customer["routes"]:
            path = " → ".join(route["node_names"])
            lines.append(
                f"- {path}: capacity {route['capacity']} units, "
                f"lead time {route['lead_time_days']} days, "
                f"unit cost {route['unit_cost']}, reliability {route['reliability']}"
            )
        lines.append("")
    lines.extend(
        [
            "## Definitions",
            "",
            "- Unmet demand: customer units that no feasible on-time path can fill.",
            "- Service level: fulfilled demand divided by total demand.",
            "- Added lead time: disrupted demand-weighted lead time minus the undisrupted baseline.",
            "- Disconnecting firm: a node whose removal leaves a customer with no path from any supplier.",
            "",
        ]
    )
    return "\n".join(lines)
