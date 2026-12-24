"""Small fixture networks with known structure."""

from app.domain.models import Entity, Network, Relationship


def entity(**kwargs) -> Entity:
    return Entity(**kwargs)


def relationship(**kwargs) -> Relationship:
    defaults = {
        "commodity": "units",
        "reliability": 0.95,
        "unit_cost": 4.0,
        "lead_time_days": 3,
        "capacity": 100,
    }
    defaults.update(kwargs)
    return Relationship(**defaults)


def single_source_network() -> Network:
    return Network(
        entities=[
            entity(id="s1", name="North Mill Supply", entity_type="supplier", region="North", capacity=80),
            entity(id="m1", name="Harbor Assembly", entity_type="manufacturer", region="Coast", capacity=80),
            entity(id="d1", name="East DC", entity_type="distributor", region="East", capacity=80),
            entity(
                id="c1",
                name="City Retail",
                entity_type="customer",
                region="East",
                demand=50,
                tolerance_days=21,
            ),
        ],
        relationships=[
            relationship(id="r1", source_id="s1", target_id="m1", capacity=80, lead_time_days=4, unit_cost=3.0),
            relationship(id="r2", source_id="m1", target_id="d1", capacity=80, lead_time_days=2, unit_cost=2.0),
            relationship(id="r3", source_id="d1", target_id="c1", capacity=80, lead_time_days=1, unit_cost=1.5),
        ],
    )


def dual_source_network() -> Network:
    return Network(
        entities=[
            entity(id="s1", name="Primary Forge", entity_type="supplier", region="West", capacity=40),
            entity(id="s2", name="Alternate Forge", entity_type="supplier", region="East", capacity=70),
            entity(id="m1", name="Central Plant", entity_type="manufacturer", region="Central", capacity=90),
            entity(
                id="c1",
                name="Plant Customer",
                entity_type="customer",
                region="Central",
                demand=60,
                tolerance_days=14,
            ),
        ],
        relationships=[
            relationship(
                id="r1",
                source_id="s1",
                target_id="m1",
                capacity=40,
                lead_time_days=3,
                unit_cost=5.0,
                reliability=0.98,
            ),
            relationship(
                id="r2",
                source_id="s2",
                target_id="m1",
                capacity=70,
                lead_time_days=6,
                unit_cost=6.5,
                reliability=0.93,
            ),
            relationship(
                id="r3",
                source_id="m1",
                target_id="c1",
                capacity=90,
                lead_time_days=2,
                unit_cost=1.0,
                reliability=0.99,
            ),
        ],
    )
