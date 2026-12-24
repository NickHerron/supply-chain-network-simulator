from app.domain.graph import build_digraph, network_summary
from app.domain.models import Entity, Network, Relationship
from app.domain.validation import disconnected_customers, validate_network
from tests.fixtures import dual_source_network, entity, relationship, single_source_network


def codes(network: Network) -> set[str]:
    return {issue.code for issue in validate_network(network)}


def test_valid_single_source_network_builds_a_dag():
    network = single_source_network()
    assert validate_network(network) == []
    graph = build_digraph(network)
    assert graph.number_of_nodes() == 4
    assert graph.number_of_edges() == 3
    assert graph["s1"]["m1"]["capacity"] == 80
    assert graph["d1"]["c1"]["lead_time_days"] == 1


def test_rejects_reverse_and_same_echelon_edges():
    network = single_source_network()
    network.relationships.append(
        relationship(id="bad", source_id="c1", target_id="s1", capacity=10)
    )
    assert "relationship.direction" in codes(network)

    network = single_source_network()
    network.entities.append(
        entity(id="s2", name="Second Supply", entity_type="supplier", capacity=20)
    )
    network.relationships.append(
        relationship(id="same", source_id="s1", target_id="s2", capacity=10)
    )
    assert "relationship.direction" in codes(network)


def test_rejects_self_loop_and_duplicate_lane():
    network = single_source_network()
    network.relationships.append(
        relationship(id="loop", source_id="m1", target_id="m1", capacity=10)
    )
    found = codes(network)
    assert "relationship.self_loop" in found

    network = single_source_network()
    network.relationships.append(
        relationship(id="dup", source_id="s1", target_id="m1", capacity=10)
    )
    assert "network.duplicate_relationship" in codes(network)


def test_legal_bypass_lane_stays_acyclic():
    network = single_source_network()
    network.relationships.append(
        relationship(id="bypass", source_id="s1", target_id="d1", capacity=20)
    )
    assert validate_network(network) == []


def test_cycle_detection_on_constructed_graph():
    network = single_source_network()
    network.relationships.append(
        Relationship(
            id="back",
            source_id="d1",
            target_id="m1",
            capacity=10,
            lead_time_days=1,
            unit_cost=1.0,
            reliability=0.9,
        )
    )
    found = codes(network)
    assert "relationship.direction" in found
    assert "network.cycle" in found


def test_capacity_cost_reliability_and_demand_bounds():
    network = single_source_network()
    network.entities[0] = entity(
        id="s1", name="North Mill Supply", entity_type="supplier", capacity=0
    )
    assert "entity.capacity" in codes(network)

    network = single_source_network()
    network.relationships[0] = relationship(
        id="r1",
        source_id="s1",
        target_id="m1",
        capacity=80,
        unit_cost=0,
        reliability=1.2,
        lead_time_days=400,
    )
    found = codes(network)
    assert "relationship.cost" in found
    assert "relationship.reliability" in found
    assert "relationship.lead_time" in found

    network = single_source_network()
    network.entities[3] = entity(
        id="c1", name="City Retail", entity_type="customer", demand=0, tolerance_days=21
    )
    assert "entity.demand" in codes(network)


def test_duplicate_names_and_missing_endpoints():
    network = single_source_network()
    network.entities.append(
        entity(id="s9", name="north mill supply", entity_type="supplier", capacity=10)
    )
    assert "network.duplicate_entity_name" in codes(network)

    network = single_source_network()
    network.relationships.append(
        relationship(id="ghost", source_id="missing", target_id="c1")
    )
    assert "relationship.source" in codes(network)


def test_disconnected_customer_is_reported_without_crashing():
    network = dual_source_network()
    network.entities.append(
        entity(
            id="c2",
            name="Isolated Buyer",
            entity_type="customer",
            demand=12,
            tolerance_days=10,
        )
    )
    assert validate_network(network) == []
    assert disconnected_customers(network) == ["c2"]
    summary = network_summary(network)
    assert summary["disconnected_customers"] == ["c2"]
    assert summary["valid"] is True


def test_customer_cannot_carry_capacity_and_supplier_cannot_carry_demand():
    network = Network(
        entities=[
            Entity(
                id="c1",
                name="Buyer",
                entity_type="customer",
                demand=10,
                capacity=5,
                tolerance_days=7,
            )
        ]
    )
    assert "entity.capacity" in codes(network)

    network = Network(
        entities=[
            Entity(
                id="s1",
                name="Source",
                entity_type="supplier",
                capacity=10,
                demand=4,
            )
        ]
    )
    assert "entity.demand" in codes(network)
