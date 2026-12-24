"""Apply teaching-model disruptions to a copy of a supply network."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Literal

from ..domain.models import Entity, Network, Relationship

DisruptionKind = Literal["delay", "shortage", "disruption"]
TargetKind = Literal["entity", "relationship"]


@dataclass(frozen=True)
class Disruption:
    id: str
    kind: DisruptionKind
    target_kind: TargetKind
    target_id: str
    extra_lead_time_days: int = 0
    remaining_capacity_pct: float = 100.0
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind,
            "target_kind": self.target_kind,
            "target_id": self.target_id,
            "extra_lead_time_days": self.extra_lead_time_days,
            "remaining_capacity_pct": self.remaining_capacity_pct,
            "note": self.note,
        }


def disruption_from_dict(data: dict[str, Any]) -> Disruption:
    return Disruption(
        id=str(data["id"]),
        kind=data["kind"],
        target_kind=data["target_kind"],
        target_id=str(data["target_id"]),
        extra_lead_time_days=int(data.get("extra_lead_time_days") or 0),
        remaining_capacity_pct=float(
            100.0 if data.get("remaining_capacity_pct") is None else data["remaining_capacity_pct"]
        ),
        note=str(data.get("note") or ""),
    )


def validate_disruption(disruption: Disruption, network: Network) -> list[str]:
    errors: list[str] = []
    if disruption.kind not in {"delay", "shortage", "disruption"}:
        errors.append("Disruption kind must be delay, shortage, or disruption.")
    if disruption.target_kind not in {"entity", "relationship"}:
        errors.append("Disruption target must be an entity or a relationship.")
    entity_ids = {entity.id for entity in network.entities}
    relationship_ids = {rel.id for rel in network.relationships}
    if disruption.target_kind == "entity" and disruption.target_id not in entity_ids:
        errors.append("Disruption target entity was not found.")
    if disruption.target_kind == "relationship" and disruption.target_id not in relationship_ids:
        errors.append("Disruption target lane was not found.")
    if disruption.kind == "delay":
        if disruption.target_kind != "relationship":
            errors.append("A transportation delay must target a supply lane.")
        if disruption.extra_lead_time_days < 1 or disruption.extra_lead_time_days > 365:
            errors.append("Delay must add between 1 and 365 days.")
    if disruption.kind == "shortage":
        if disruption.remaining_capacity_pct < 0 or disruption.remaining_capacity_pct > 99:
            errors.append("A shortage must leave between 0 and 99 percent of capacity.")
    if disruption.kind == "disruption" and disruption.remaining_capacity_pct not in {0, 0.0}:
        # Offline events always remove the target. The field is ignored if omitted.
        pass
    return errors


def apply_disruptions(network: Network, disruptions: list[Disruption]) -> Network:
    """Return a new network with delays, shortages, and offline targets applied."""
    entities = {entity.id: deepcopy(entity) for entity in network.entities}
    relationships = {rel.id: deepcopy(rel) for rel in network.relationships}
    offline_entities: set[str] = set()
    offline_relationships: set[str] = set()

    for disruption in disruptions:
        if disruption.kind == "delay" and disruption.target_id in relationships:
            rel = relationships[disruption.target_id]
            relationships[disruption.target_id] = Relationship(
                id=rel.id,
                source_id=rel.source_id,
                target_id=rel.target_id,
                capacity=rel.capacity,
                lead_time_days=rel.lead_time_days + disruption.extra_lead_time_days,
                unit_cost=rel.unit_cost,
                reliability=rel.reliability,
                commodity=rel.commodity,
            )
        elif disruption.kind == "shortage":
            factor = max(0.0, min(disruption.remaining_capacity_pct, 99.0)) / 100.0
            if disruption.target_kind == "relationship" and disruption.target_id in relationships:
                rel = relationships[disruption.target_id]
                relationships[disruption.target_id] = Relationship(
                    id=rel.id,
                    source_id=rel.source_id,
                    target_id=rel.target_id,
                    capacity=max(0, int(rel.capacity * factor)),
                    lead_time_days=rel.lead_time_days,
                    unit_cost=rel.unit_cost,
                    reliability=rel.reliability,
                    commodity=rel.commodity,
                )
            elif disruption.target_kind == "entity" and disruption.target_id in entities:
                entity = entities[disruption.target_id]
                if entity.capacity is not None:
                    entities[disruption.target_id] = Entity(
                        id=entity.id,
                        name=entity.name,
                        entity_type=entity.entity_type,
                        region=entity.region,
                        capacity=max(0, int(entity.capacity * factor)),
                        demand=entity.demand,
                        tolerance_days=entity.tolerance_days,
                        notes=entity.notes,
                        x=entity.x,
                        y=entity.y,
                    )
        elif disruption.kind == "disruption":
            if disruption.target_kind == "entity":
                offline_entities.add(disruption.target_id)
            else:
                offline_relationships.add(disruption.target_id)

    kept_entities = []
    for entity in entities.values():
        if entity.id in offline_entities:
            kept_entities.append(
                Entity(
                    id=entity.id,
                    name=entity.name,
                    entity_type=entity.entity_type,
                    region=entity.region,
                    capacity=0 if entity.capacity is not None else None,
                    demand=entity.demand,
                    tolerance_days=entity.tolerance_days,
                    notes=entity.notes,
                    x=entity.x,
                    y=entity.y,
                )
            )
        else:
            kept_entities.append(entity)

    kept_relationships = []
    for rel in relationships.values():
        if (
            rel.id in offline_relationships
            or rel.source_id in offline_entities
            or rel.target_id in offline_entities
            or rel.capacity <= 0
        ):
            continue
        kept_relationships.append(rel)

    return Network(entities=kept_entities, relationships=kept_relationships)
