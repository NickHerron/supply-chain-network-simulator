from app.engine.analysis import alternate_routes, analyze_network, disconnecting_nodes
from app.engine.disruptions import Disruption
from app.packs import pack_network
from tests.fixtures import dual_source_network, single_source_network


def names(findings):
    return {item["name"] for item in findings}


def test_single_source_marks_the_only_chain_as_disconnecting():
    findings = disconnecting_nodes(single_source_network())
    assert names(findings) == {"North Mill Supply", "Harbor Assembly", "East DC"}
    supplier = next(item for item in findings if item["name"] == "North Mill Supply")
    assert supplier["disconnected_customers"][0]["name"] == "City Retail"


def test_dual_source_suppliers_are_not_disconnecting_but_the_plant_is():
    findings = disconnecting_nodes(dual_source_network())
    assert "Primary Forge" not in names(findings)
    assert "Alternate Forge" not in names(findings)
    assert "Central Plant" in names(findings)


def test_dual_source_lists_two_capacity_limited_routes():
    routes = alternate_routes(dual_source_network())
    customer = routes[0]
    assert customer["route_count"] == 2
    capacities = {item["supplier_id"]: item["capacity"] for item in customer["routes"]}
    assert capacities["s1"] == 40
    assert capacities["s2"] == 70
    costs = [item["unit_cost"] for item in customer["routes"]]
    assert costs[0] < costs[1]


def test_primary_disruption_leaves_the_alternate_route():
    analysis = analyze_network(
        dual_source_network(),
        [Disruption(id="d1", kind="disruption", target_kind="entity", target_id="s1")],
    )
    customer = analysis["alternate_routes"][0]
    assert customer["route_count"] == 1
    assert customer["routes"][0]["supplier_id"] == "s2"
    assert customer["routes"][0]["capacity"] == 70
    assert "Primary Forge" not in {item["name"] for item in analysis["disconnecting_nodes"]}


def test_regional_cross_lane_gives_west_market_an_alternate_route():
    analysis = analyze_network(pack_network("regional-disruption"))
    west = next(item for item in analysis["alternate_routes"] if item["name"] == "West Market")
    east = next(item for item in analysis["alternate_routes"] if item["name"] == "East Market")
    assert west["route_count"] == 2
    assert east["route_count"] == 1
    west_caps = sorted(route["capacity"] for route in west["routes"])
    assert west_caps == [30, 70]
