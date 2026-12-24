from app.engine.disruptions import Disruption, apply_disruptions
from app.engine.simulate import allocate_flow, enumerate_source_paths, simulate_network
from app.packs import pack_network
from tests.fixtures import dual_source_network, single_source_network


def test_single_source_baseline_fills_reachable_demand():
    result = allocate_flow(single_source_network())
    assert result["metrics"]["unmet_demand"] == 0
    assert result["metrics"]["service_level"] == 1
    assert result["metrics"]["fulfilled_demand"] == 50
    assert result["allocations"][0]["lead_time_days"] == 7


def test_sole_supplier_disruption_creates_unmet_demand():
    network = single_source_network()
    result = simulate_network(
        network,
        [
            Disruption(
                id="d1",
                kind="disruption",
                target_kind="entity",
                target_id="s1",
            )
        ],
    )
    assert result["baseline"]["unmet_demand"] == 0
    assert result["metrics"]["unmet_demand"] == 50
    assert result["metrics"]["service_level"] == 0
    assert result["customers"][0]["reachable"] is False


def test_dual_source_uses_cheaper_lane_until_capacity_binds():
    network = dual_source_network()
    paths = enumerate_source_paths(network, "c1")
    assert len(paths) == 2
    assert paths[0].supplier_id == "s1"
    assert paths[0].capacity == 40
    result = allocate_flow(network)
    by_supplier = {item["supplier_id"]: item["quantity"] for item in result["allocations"]}
    assert by_supplier["s1"] == 40
    assert by_supplier["s2"] == 20
    assert result["metrics"]["unmet_demand"] == 0


def test_primary_disruption_shifts_flow_to_alternate_source():
    result = simulate_network(
        dual_source_network(),
        [Disruption(id="d1", kind="disruption", target_kind="entity", target_id="s1")],
    )
    assert result["metrics"]["unmet_demand"] == 0
    assert result["allocations"][0]["supplier_id"] == "s2"
    assert result["metrics"]["weighted_lead_time_days"] == 8
    assert result["baseline"]["weighted_lead_time_days"] == 6
    assert result["metrics"]["added_lead_time_days"] == 2


def test_delay_beyond_tolerance_blocks_on_time_fill():
    network = single_source_network()
    result = simulate_network(
        network,
        [
            Disruption(
                id="d1",
                kind="delay",
                target_kind="relationship",
                target_id="r3",
                extra_lead_time_days=20,
            )
        ],
    )
    # Baseline path is 7 days; customer tolerance is 21. +20 makes 27.
    assert result["metrics"]["unmet_demand"] == 50
    assert result["metrics"]["service_level"] == 0


def test_lane_shortage_caps_flow_by_remaining_capacity():
    network = single_source_network()
    disrupted = apply_disruptions(
        network,
        [
            Disruption(
                id="d1",
                kind="shortage",
                target_kind="relationship",
                target_id="r1",
                remaining_capacity_pct=25,
            )
        ],
    )
    lane = next(rel for rel in disrupted.relationships if rel.id == "r1")
    assert lane.capacity == 20
    result = allocate_flow(disrupted)
    assert result["metrics"]["fulfilled_demand"] == 20
    assert result["metrics"]["unmet_demand"] == 30


def test_regional_pack_west_outage_leaves_east_served():
    network = pack_network("regional-disruption")
    west = next(entity.id for entity in network.entities if entity.name == "West Timber")
    result = simulate_network(
        network,
        [Disruption(id="d1", kind="disruption", target_kind="entity", target_id=west)],
    )
    customers = {item["name"]: item for item in result["customers"]}
    assert customers["East Market"]["unmet"] == 0
    # East region has 70 units of capacity. East Market takes 50, so the
    # cross-region lane can cover only the remaining 20 of West Market's 50.
    assert customers["West Market"]["fulfilled"] == 20
    assert customers["West Market"]["unmet"] == 30
