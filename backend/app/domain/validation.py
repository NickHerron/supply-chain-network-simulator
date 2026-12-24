"""Boundary validation for entities, relationships, and whole networks."""

from __future__ import annotations

from dataclasses import dataclass

import networkx as nx

from .models import (
    ALLOWED_RELATIONSHIPS,
    DEFAULT_TOLERANCE_DAYS,
    ENTITY_TYPES,
    MAX_CAPACITY,
    MAX_COMMODITY_LENGTH,
    MAX_DEMAND,
    MAX_LEAD_TIME_DAYS,
    MAX_NAME_LENGTH,
    MAX_NOTES_LENGTH,
    MAX_REGION_LENGTH,
    MAX_RELIABILITY,
    MAX_TOLERANCE_DAYS,
    MAX_UNIT_COST,
    MIN_CAPACITY,
    MIN_DEMAND,
    MIN_LEAD_TIME_DAYS,
    MIN_RELIABILITY,
    MIN_TOLERANCE_DAYS,
    MIN_UNIT_COST,
    SUPPLY_TYPES,
    Entity,
    Network,
    Relationship,
)


@dataclass(frozen=True)
class ValidationIssue:
    code: str
    message: str
    path: str = ""

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "path": self.path}


class NetworkValidationError(ValueError):
    def __init__(self, issues: list[ValidationIssue]):
        self.issues = issues
        summary = "; ".join(issue.message for issue in issues[:6])
        super().__init__(summary or "Network validation failed")


def validate_entity(entity: Entity, path: str = "entity") -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not entity.id or not str(entity.id).strip():
        issues.append(ValidationIssue("entity.id", "Entity id is required.", f"{path}.id"))
    name = (entity.name or "").strip()
    if not name:
        issues.append(ValidationIssue("entity.name", "Entity name is required.", f"{path}.name"))
    elif len(name) > MAX_NAME_LENGTH:
        issues.append(
            ValidationIssue(
                "entity.name",
                f"Entity name must be at most {MAX_NAME_LENGTH} characters.",
                f"{path}.name",
            )
        )
    if entity.entity_type not in ENTITY_TYPES:
        issues.append(
            ValidationIssue(
                "entity.type",
                "Entity type must be supplier, manufacturer, distributor, or customer.",
                f"{path}.entity_type",
            )
        )
    if len(entity.region or "") > MAX_REGION_LENGTH:
        issues.append(
            ValidationIssue(
                "entity.region",
                f"Region must be at most {MAX_REGION_LENGTH} characters.",
                f"{path}.region",
            )
        )
    if len(entity.notes or "") > MAX_NOTES_LENGTH:
        issues.append(
            ValidationIssue(
                "entity.notes",
                f"Notes must be at most {MAX_NOTES_LENGTH} characters.",
                f"{path}.notes",
            )
        )

    if entity.entity_type in SUPPLY_TYPES:
        issues.extend(_require_bounded_int(
            entity.capacity,
            MIN_CAPACITY,
            MAX_CAPACITY,
            "entity.capacity",
            "Supply-node capacity",
            f"{path}.capacity",
            unit="units per period",
        ))
        if entity.demand is not None:
            issues.append(
                ValidationIssue(
                    "entity.demand",
                    "Only customers carry demand.",
                    f"{path}.demand",
                )
            )
    elif entity.entity_type == "customer":
        issues.extend(_require_bounded_int(
            entity.demand,
            MIN_DEMAND,
            MAX_DEMAND,
            "entity.demand",
            "Customer demand",
            f"{path}.demand",
            unit="units per period",
        ))
        tolerance = (
            DEFAULT_TOLERANCE_DAYS
            if entity.tolerance_days is None
            else entity.tolerance_days
        )
        issues.extend(_require_bounded_int(
            tolerance,
            MIN_TOLERANCE_DAYS,
            MAX_TOLERANCE_DAYS,
            "entity.tolerance",
            "Customer lead-time tolerance",
            f"{path}.tolerance_days",
            unit="days",
        ))
        if entity.capacity is not None:
            issues.append(
                ValidationIssue(
                    "entity.capacity",
                    "Customers do not carry supply capacity.",
                    f"{path}.capacity",
                )
            )
    return issues


def validate_relationship(
    relationship: Relationship,
    entities: dict[str, Entity],
    path: str = "relationship",
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    if not relationship.id or not str(relationship.id).strip():
        issues.append(
            ValidationIssue("relationship.id", "Relationship id is required.", f"{path}.id")
        )
    if relationship.source_id == relationship.target_id:
        issues.append(
            ValidationIssue(
                "relationship.self_loop",
                "A relationship cannot start and end at the same entity.",
                path,
            )
        )
    source = entities.get(relationship.source_id)
    target = entities.get(relationship.target_id)
    if source is None:
        issues.append(
            ValidationIssue(
                "relationship.source",
                f"Unknown source entity '{relationship.source_id}'.",
                f"{path}.source_id",
            )
        )
    if target is None:
        issues.append(
            ValidationIssue(
                "relationship.target",
                f"Unknown target entity '{relationship.target_id}'.",
                f"{path}.target_id",
            )
        )
    if source is not None and target is not None:
        pair = (source.entity_type, target.entity_type)
        if pair not in ALLOWED_RELATIONSHIPS:
            issues.append(
                ValidationIssue(
                    "relationship.direction",
                    (
                        f"Illegal supply direction {source.entity_type} -> "
                        f"{target.entity_type}. Flow must move downstream."
                    ),
                    path,
                )
            )
    issues.extend(_require_bounded_int(
        relationship.capacity,
        MIN_CAPACITY,
        MAX_CAPACITY,
        "relationship.capacity",
        "Lane capacity",
        f"{path}.capacity",
        unit="units per period",
    ))
    issues.extend(_require_bounded_int(
        relationship.lead_time_days,
        MIN_LEAD_TIME_DAYS,
        MAX_LEAD_TIME_DAYS,
        "relationship.lead_time",
        "Lead time",
        f"{path}.lead_time_days",
        unit="days",
    ))
    if not isinstance(relationship.unit_cost, (int, float)) or isinstance(
        relationship.unit_cost, bool
    ):
        issues.append(
            ValidationIssue(
                "relationship.cost",
                "Unit cost must be a number.",
                f"{path}.unit_cost",
            )
        )
    elif not (MIN_UNIT_COST <= float(relationship.unit_cost) <= MAX_UNIT_COST):
        issues.append(
            ValidationIssue(
                "relationship.cost",
                f"Unit cost must be between {MIN_UNIT_COST} and {MAX_UNIT_COST}.",
                f"{path}.unit_cost",
            )
        )
    if not isinstance(relationship.reliability, (int, float)) or isinstance(
        relationship.reliability, bool
    ):
        issues.append(
            ValidationIssue(
                "relationship.reliability",
                "Reliability must be a number.",
                f"{path}.reliability",
            )
        )
    elif not (MIN_RELIABILITY <= float(relationship.reliability) <= MAX_RELIABILITY):
        issues.append(
            ValidationIssue(
                "relationship.reliability",
                f"Reliability must be between {MIN_RELIABILITY} and {MAX_RELIABILITY}.",
                f"{path}.reliability",
            )
        )
    commodity = (relationship.commodity or "").strip()
    if not commodity:
        issues.append(
            ValidationIssue(
                "relationship.commodity",
                "Commodity is required.",
                f"{path}.commodity",
            )
        )
    elif len(commodity) > MAX_COMMODITY_LENGTH:
        issues.append(
            ValidationIssue(
                "relationship.commodity",
                f"Commodity must be at most {MAX_COMMODITY_LENGTH} characters.",
                f"{path}.commodity",
            )
        )
    return issues


def validate_network(network: Network, *, raise_on_error: bool = False) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    seen_ids: set[str] = set()
    seen_names: set[str] = set()

    for index, entity in enumerate(network.entities):
        path = f"entities[{index}]"
        issues.extend(validate_entity(entity, path))
        if entity.id in seen_ids:
            issues.append(
                ValidationIssue(
                    "network.duplicate_entity_id",
                    f"Duplicate entity id '{entity.id}'.",
                    f"{path}.id",
                )
            )
        seen_ids.add(entity.id)
        name_key = entity.name.strip().lower()
        if name_key:
            if name_key in seen_names:
                issues.append(
                    ValidationIssue(
                        "network.duplicate_entity_name",
                        f"Duplicate entity name '{entity.name}'.",
                        f"{path}.name",
                    )
                )
            seen_names.add(name_key)

    entities = network.entity_map()
    seen_rel_ids: set[str] = set()
    seen_pairs: set[tuple[str, str]] = set()

    for index, relationship in enumerate(network.relationships):
        path = f"relationships[{index}]"
        issues.extend(validate_relationship(relationship, entities, path))
        if relationship.id in seen_rel_ids:
            issues.append(
                ValidationIssue(
                    "network.duplicate_relationship_id",
                    f"Duplicate relationship id '{relationship.id}'.",
                    f"{path}.id",
                )
            )
        seen_rel_ids.add(relationship.id)
        pair = (relationship.source_id, relationship.target_id)
        if pair in seen_pairs:
            issues.append(
                ValidationIssue(
                    "network.duplicate_relationship",
                    "A directed supply relationship already exists between these entities.",
                    path,
                )
            )
        seen_pairs.add(pair)

    graph = nx.DiGraph()
    graph.add_nodes_from(entities)
    for relationship in network.relationships:
        if relationship.source_id in entities and relationship.target_id in entities:
            if relationship.source_id != relationship.target_id:
                graph.add_edge(relationship.source_id, relationship.target_id)

    if graph.number_of_nodes() and not nx.is_directed_acyclic_graph(graph):
        cycles = list(nx.simple_cycles(graph))
        preview = " -> ".join(cycles[0] + [cycles[0][0]]) if cycles else "cycle"
        issues.append(
            ValidationIssue(
                "network.cycle",
                f"Supply relationships must form a directed acyclic graph. Cycle: {preview}.",
                "relationships",
            )
        )

    if raise_on_error and issues:
        raise NetworkValidationError(issues)
    return issues


def disconnected_customers(network: Network) -> list[str]:
    """Return customer ids with no directed path from any supplier."""
    entities = network.entity_map()
    graph = nx.DiGraph()
    graph.add_nodes_from(entities)
    for relationship in network.relationships:
        if relationship.source_id in entities and relationship.target_id in entities:
            graph.add_edge(relationship.source_id, relationship.target_id)

    suppliers = [
        entity.id for entity in network.entities if entity.entity_type == "supplier"
    ]
    disconnected: list[str] = []
    for entity in network.entities:
        if entity.entity_type != "customer":
            continue
        reachable = any(
            supplier in graph and entity.id in graph and nx.has_path(graph, supplier, entity.id)
            for supplier in suppliers
        )
        if not reachable:
            disconnected.append(entity.id)
    return disconnected


def _require_bounded_int(
    value: int | None,
    minimum: int,
    maximum: int,
    code: str,
    label: str,
    path: str,
    unit: str,
) -> list[ValidationIssue]:
    if value is None:
        return [ValidationIssue(code, f"{label} is required.", path)]
    if isinstance(value, bool) or not isinstance(value, int):
        return [ValidationIssue(code, f"{label} must be an integer.", path)]
    if value < minimum or value > maximum:
        return [
            ValidationIssue(
                code,
                f"{label} must be between {minimum} and {maximum} {unit}.",
                path,
            )
        ]
    return []
