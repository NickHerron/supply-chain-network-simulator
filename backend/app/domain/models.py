"""Supply-chain entities and directed supply relationships.

This is a teaching model. Quantities are planning-period units, lead times are
days, costs are currency per unit, and reliability is a probability in (0, 1].
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

EntityType = Literal["supplier", "manufacturer", "distributor", "customer"]

ENTITY_TYPES: tuple[EntityType, ...] = (
    "supplier",
    "manufacturer",
    "distributor",
    "customer",
)

# Directed flow is upstream -> downstream. Same-echelon and reverse edges are illegal.
ALLOWED_RELATIONSHIPS: frozenset[tuple[EntityType, EntityType]] = frozenset(
    {
        ("supplier", "manufacturer"),
        ("supplier", "distributor"),
        ("manufacturer", "distributor"),
        ("manufacturer", "customer"),
        ("distributor", "customer"),
    }
)

SUPPLY_TYPES: frozenset[EntityType] = frozenset(
    {"supplier", "manufacturer", "distributor"}
)

MAX_NAME_LENGTH = 80
MAX_REGION_LENGTH = 40
MAX_NOTES_LENGTH = 400
MAX_COMMODITY_LENGTH = 40
MIN_CAPACITY = 1
MAX_CAPACITY = 1_000_000
MIN_DEMAND = 1
MAX_DEMAND = 1_000_000
MIN_LEAD_TIME_DAYS = 0
MAX_LEAD_TIME_DAYS = 365
MIN_UNIT_COST = 0.01
MAX_UNIT_COST = 1_000_000.0
MIN_RELIABILITY = 0.01
MAX_RELIABILITY = 1.0
MIN_TOLERANCE_DAYS = 0
MAX_TOLERANCE_DAYS = 365
DEFAULT_TOLERANCE_DAYS = 21
DEFAULT_COMMODITY = "units"


@dataclass(frozen=True)
class Entity:
    id: str
    name: str
    entity_type: EntityType
    region: str = ""
    capacity: int | None = None
    demand: int | None = None
    tolerance_days: int | None = None
    notes: str = ""
    x: float | None = None
    y: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class Relationship:
    id: str
    source_id: str
    target_id: str
    capacity: int
    lead_time_days: int
    unit_cost: float
    reliability: float
    commodity: str = DEFAULT_COMMODITY

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Network:
    entities: list[Entity] = field(default_factory=list)
    relationships: list[Relationship] = field(default_factory=list)

    def entity_map(self) -> dict[str, Entity]:
        return {entity.id: entity for entity in self.entities}

    def to_dict(self) -> dict[str, Any]:
        return {
            "entities": [entity.to_dict() for entity in self.entities],
            "relationships": [rel.to_dict() for rel in self.relationships],
        }


def entity_from_dict(data: dict[str, Any]) -> Entity:
    return Entity(
        id=str(data["id"]),
        name=str(data["name"]),
        entity_type=data["entity_type"],
        region=str(data.get("region") or ""),
        capacity=_optional_int(data.get("capacity")),
        demand=_optional_int(data.get("demand")),
        tolerance_days=_optional_int(data.get("tolerance_days")),
        notes=str(data.get("notes") or ""),
        x=_optional_float(data.get("x")),
        y=_optional_float(data.get("y")),
    )


def relationship_from_dict(data: dict[str, Any]) -> Relationship:
    return Relationship(
        id=str(data["id"]),
        source_id=str(data["source_id"]),
        target_id=str(data["target_id"]),
        capacity=int(data["capacity"]),
        lead_time_days=int(data["lead_time_days"]),
        unit_cost=float(data["unit_cost"]),
        reliability=float(data["reliability"]),
        commodity=str(data.get("commodity") or DEFAULT_COMMODITY),
    )


def network_from_dict(data: dict[str, Any]) -> Network:
    return Network(
        entities=[entity_from_dict(item) for item in data.get("entities", [])],
        relationships=[
            relationship_from_dict(item) for item in data.get("relationships", [])
        ],
    )


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
