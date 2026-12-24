"""Scenario store: load, validate, and persist supply networks."""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from typing import Any

from .domain.graph import network_summary
from .domain.models import (
    DEFAULT_COMMODITY,
    DEFAULT_TOLERANCE_DAYS,
    Entity,
    Network,
    Relationship,
    entity_from_dict,
    relationship_from_dict,
)
from .domain.validation import NetworkValidationError, validate_network
from .engine.disruptions import Disruption, disruption_from_dict, validate_disruption
from .engine.analysis import analyze_network
from .engine.compare import compare_scenarios
from .engine.report import render_report
from .engine.simulate import simulate_network
from .packs import PACKS, pack_network


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:10]}"


class StoreError(Exception):
    def __init__(self, message: str, status_code: int = 400, issues: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.issues = issues or []


class ScenarioStore:
    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection

    def list_scenarios(self) -> list[dict[str, Any]]:
        rows = self.connection.execute(
            """
            SELECT s.*,
                   (SELECT COUNT(*) FROM entities e WHERE e.scenario_id = s.id) AS entity_count,
                   (SELECT COUNT(*) FROM relationships r WHERE r.scenario_id = s.id) AS relationship_count
            FROM scenarios s
            ORDER BY s.updated_at DESC, s.name ASC
            """
        ).fetchall()
        return [dict(row) for row in rows]

    def create_scenario(
        self,
        name: str,
        description: str = "",
        pack_id: str | None = None,
        network: Network | None = None,
    ) -> dict[str, Any]:
        name = _require_name(name)
        scenario_id = new_id("scn")
        now = utc_now()
        if pack_id:
            if pack_id not in PACKS:
                raise StoreError(f"Unknown scenario pack '{pack_id}'.", 404)
            network = _remap_network(pack_network(pack_id))
            if not description:
                description = PACKS[pack_id]["description"]
            if name == PACKS[pack_id]["name"] or not name:
                name = PACKS[pack_id]["name"]
        network = network or Network()
        _assert_valid(network)
        self.connection.execute(
            """
            INSERT INTO scenarios (id, name, description, pack_id, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (scenario_id, name, description or "", pack_id, now, now),
        )
        self._replace_network(scenario_id, network)
        return self.get_scenario(scenario_id)

    def get_scenario(self, scenario_id: str) -> dict[str, Any]:
        row = self._scenario_row(scenario_id)
        network = self.load_network(scenario_id)
        payload = dict(row)
        payload["network"] = network.to_dict()
        payload["summary"] = network_summary(network)
        payload["disruptions"] = [item.to_dict() for item in self.list_disruptions(scenario_id)]
        return payload

    def update_scenario(self, scenario_id: str, name: str | None, description: str | None) -> dict[str, Any]:
        self._scenario_row(scenario_id)
        current = self._scenario_row(scenario_id)
        next_name = _require_name(name) if name is not None else current["name"]
        next_description = current["description"] if description is None else description
        self.connection.execute(
            "UPDATE scenarios SET name = ?, description = ?, updated_at = ? WHERE id = ?",
            (next_name, next_description, utc_now(), scenario_id),
        )
        return self.get_scenario(scenario_id)

    def delete_scenario(self, scenario_id: str) -> None:
        self._scenario_row(scenario_id)
        self.connection.execute("DELETE FROM scenarios WHERE id = ?", (scenario_id,))

    def clone_scenario(self, scenario_id: str, name: str | None = None) -> dict[str, Any]:
        source = self.get_scenario(scenario_id)
        clone_name = name or f"{source['name']} copy"
        network = self.load_network(scenario_id)
        remapped, id_map = _remap_network(network, return_map=True)
        cloned = self.create_scenario(
            clone_name,
            description=source["description"],
            network=remapped,
        )
        for disruption in self.list_disruptions(scenario_id):
            mapped_target = id_map.get(disruption.target_id, disruption.target_id)
            self.add_disruption(
                cloned["id"],
                {
                    "kind": disruption.kind,
                    "target_kind": disruption.target_kind,
                    "target_id": mapped_target,
                    "extra_lead_time_days": disruption.extra_lead_time_days,
                    "remaining_capacity_pct": disruption.remaining_capacity_pct,
                    "note": disruption.note,
                },
            )
        return self.get_scenario(cloned["id"])

    def load_network(self, scenario_id: str) -> Network:
        self._scenario_row(scenario_id)
        entities = [
            entity_from_dict(dict(row))
            for row in self.connection.execute(
                "SELECT * FROM entities WHERE scenario_id = ? ORDER BY name",
                (scenario_id,),
            )
        ]
        relationships = [
            relationship_from_dict(dict(row))
            for row in self.connection.execute(
                "SELECT * FROM relationships WHERE scenario_id = ? ORDER BY id",
                (scenario_id,),
            )
        ]
        return Network(entities=entities, relationships=relationships)

    def add_entity(self, scenario_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        entity = _entity_from_payload(payload, existing_id=None)
        network.entities.append(entity)
        self._save_validated(scenario_id, network)
        return self.get_scenario(scenario_id)

    def update_entity(self, scenario_id: str, entity_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        current = next((item for item in network.entities if item.id == entity_id), None)
        if current is None:
            raise StoreError("Entity not found.", 404)
        updated = _entity_from_payload({**current.to_dict(), **payload, "id": entity_id}, existing_id=entity_id)
        network.entities = [updated if item.id == entity_id else item for item in network.entities]
        self._save_validated(scenario_id, network)
        return self.get_scenario(scenario_id)

    def delete_entity(self, scenario_id: str, entity_id: str) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        if not any(item.id == entity_id for item in network.entities):
            raise StoreError("Entity not found.", 404)
        network.entities = [item for item in network.entities if item.id != entity_id]
        network.relationships = [
            rel
            for rel in network.relationships
            if rel.source_id != entity_id and rel.target_id != entity_id
        ]
        self._save_validated(scenario_id, network)
        return self.get_scenario(scenario_id)

    def add_relationship(self, scenario_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        relationship = _relationship_from_payload(payload, existing_id=None)
        network.relationships.append(relationship)
        self._save_validated(scenario_id, network)
        return self.get_scenario(scenario_id)

    def update_relationship(
        self, scenario_id: str, relationship_id: str, payload: dict[str, Any]
    ) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        current = next((item for item in network.relationships if item.id == relationship_id), None)
        if current is None:
            raise StoreError("Relationship not found.", 404)
        updated = _relationship_from_payload(
            {**current.to_dict(), **payload, "id": relationship_id},
            existing_id=relationship_id,
        )
        network.relationships = [
            updated if item.id == relationship_id else item for item in network.relationships
        ]
        self._save_validated(scenario_id, network)
        return self.get_scenario(scenario_id)

    def delete_relationship(self, scenario_id: str, relationship_id: str) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        if not any(item.id == relationship_id for item in network.relationships):
            raise StoreError("Relationship not found.", 404)
        network.relationships = [
            item for item in network.relationships if item.id != relationship_id
        ]
        self._save_validated(scenario_id, network)
        self._drop_orphan_disruptions(scenario_id)
        return self.get_scenario(scenario_id)

    def replace_network(self, scenario_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        network = Network(
            entities=[entity_from_dict(item) for item in payload.get("entities", [])],
            relationships=[relationship_from_dict(item) for item in payload.get("relationships", [])],
        )
        self._save_validated(scenario_id, network)
        self._drop_orphan_disruptions(scenario_id)
        return self.get_scenario(scenario_id)

    def list_disruptions(self, scenario_id: str) -> list[Disruption]:
        self._scenario_row(scenario_id)
        rows = self.connection.execute(
            "SELECT * FROM disruptions WHERE scenario_id = ? ORDER BY created_at, id",
            (scenario_id,),
        ).fetchall()
        return [disruption_from_dict(dict(row)) for row in rows]

    def add_disruption(self, scenario_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        disruption = Disruption(
            id=payload.get("id") or new_id("evt"),
            kind=payload.get("kind"),
            target_kind=payload.get("target_kind"),
            target_id=str(payload.get("target_id") or ""),
            extra_lead_time_days=int(payload.get("extra_lead_time_days") or 0),
            remaining_capacity_pct=float(
                0
                if payload.get("kind") == "disruption"
                else (
                    100
                    if payload.get("remaining_capacity_pct") is None
                    else payload.get("remaining_capacity_pct")
                )
            ),
            note=str(payload.get("note") or ""),
        )
        errors = validate_disruption(disruption, network)
        if errors:
            raise StoreError(" ".join(errors), 422, [{"code": "disruption", "message": item, "path": "disruption"} for item in errors])
        self.connection.execute(
            """
            INSERT INTO disruptions (
                id, scenario_id, kind, target_kind, target_id,
                extra_lead_time_days, remaining_capacity_pct, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                disruption.id,
                scenario_id,
                disruption.kind,
                disruption.target_kind,
                disruption.target_id,
                disruption.extra_lead_time_days,
                disruption.remaining_capacity_pct,
                disruption.note,
                utc_now(),
            ),
        )
        self.connection.execute(
            "UPDATE scenarios SET updated_at = ? WHERE id = ?",
            (utc_now(), scenario_id),
        )
        return self.get_scenario(scenario_id)

    def delete_disruption(self, scenario_id: str, disruption_id: str) -> dict[str, Any]:
        self._scenario_row(scenario_id)
        cursor = self.connection.execute(
            "DELETE FROM disruptions WHERE scenario_id = ? AND id = ?",
            (scenario_id, disruption_id),
        )
        if cursor.rowcount == 0:
            raise StoreError("Disruption not found.", 404)
        return self.get_scenario(scenario_id)

    def clear_disruptions(self, scenario_id: str) -> dict[str, Any]:
        self._scenario_row(scenario_id)
        self.connection.execute("DELETE FROM disruptions WHERE scenario_id = ?", (scenario_id,))
        return self.get_scenario(scenario_id)

    def simulate(self, scenario_id: str) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        disruptions = self.list_disruptions(scenario_id)
        result = simulate_network(network, disruptions)
        result["scenario_id"] = scenario_id
        return result

    def analyze(self, scenario_id: str) -> dict[str, Any]:
        network = self.load_network(scenario_id)
        disruptions = self.list_disruptions(scenario_id)
        result = analyze_network(network, disruptions)
        result["scenario_id"] = scenario_id
        result["disruptions"] = [item.to_dict() for item in disruptions]
        return result

    def compare(self, left_id: str, right_id: str) -> dict[str, Any]:
        left = self.get_scenario(left_id)
        right = self.get_scenario(right_id)
        result = compare_scenarios(
            self.load_network(left_id),
            self.list_disruptions(left_id),
            self.load_network(right_id),
            self.list_disruptions(right_id),
        )
        result["left"]["scenario"] = {
            "id": left["id"],
            "name": left["name"],
            "description": left["description"],
        }
        result["right"]["scenario"] = {
            "id": right["id"],
            "name": right["name"],
            "description": right["description"],
        }
        return result

    def report(self, scenario_id: str) -> str:
        scenario = self.get_scenario(scenario_id)
        return render_report(scenario, self.simulate(scenario_id), self.analyze(scenario_id))

    def _drop_orphan_disruptions(self, scenario_id: str) -> None:
        network = self.load_network(scenario_id)
        entity_ids = {entity.id for entity in network.entities}
        relationship_ids = {rel.id for rel in network.relationships}
        for disruption in self.list_disruptions(scenario_id):
            missing = (
                disruption.target_kind == "entity" and disruption.target_id not in entity_ids
            ) or (
                disruption.target_kind == "relationship"
                and disruption.target_id not in relationship_ids
            )
            if missing:
                self.connection.execute(
                    "DELETE FROM disruptions WHERE id = ?", (disruption.id,)
                )

    def _save_validated(self, scenario_id: str, network: Network) -> None:
        self._scenario_row(scenario_id)
        _assert_valid(network)
        self._replace_network(scenario_id, network)
        self.connection.execute(
            "UPDATE scenarios SET updated_at = ? WHERE id = ?",
            (utc_now(), scenario_id),
        )

    def _replace_network(self, scenario_id: str, network: Network) -> None:
        self.connection.execute("DELETE FROM relationships WHERE scenario_id = ?", (scenario_id,))
        self.connection.execute("DELETE FROM entities WHERE scenario_id = ?", (scenario_id,))
        for entity in network.entities:
            self.connection.execute(
                """
                INSERT INTO entities (
                    id, scenario_id, name, entity_type, region, capacity, demand,
                    tolerance_days, notes, x, y
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    entity.id,
                    scenario_id,
                    entity.name.strip(),
                    entity.entity_type,
                    entity.region or "",
                    entity.capacity,
                    entity.demand,
                    entity.tolerance_days,
                    entity.notes or "",
                    entity.x,
                    entity.y,
                ),
            )
        for relationship in network.relationships:
            self.connection.execute(
                """
                INSERT INTO relationships (
                    id, scenario_id, source_id, target_id, capacity, lead_time_days,
                    unit_cost, reliability, commodity
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    relationship.id,
                    scenario_id,
                    relationship.source_id,
                    relationship.target_id,
                    relationship.capacity,
                    relationship.lead_time_days,
                    relationship.unit_cost,
                    relationship.reliability,
                    relationship.commodity or DEFAULT_COMMODITY,
                ),
            )

    def _scenario_row(self, scenario_id: str) -> sqlite3.Row:
        row = self.connection.execute(
            "SELECT * FROM scenarios WHERE id = ?", (scenario_id,)
        ).fetchone()
        if row is None:
            raise StoreError("Scenario not found.", 404)
        return row


def _assert_valid(network: Network) -> None:
    try:
        validate_network(network, raise_on_error=True)
    except NetworkValidationError as exc:
        raise StoreError("Network validation failed.", 422, [issue.to_dict() for issue in exc.issues]) from exc


def _require_name(name: str) -> str:
    cleaned = (name or "").strip()
    if not cleaned:
        raise StoreError("Scenario name is required.")
    if len(cleaned) > 80:
        raise StoreError("Scenario name must be at most 80 characters.")
    return cleaned


def _entity_from_payload(payload: dict[str, Any], existing_id: str | None) -> Entity:
    entity_type = payload.get("entity_type")
    tolerance = payload.get("tolerance_days")
    if entity_type == "customer" and tolerance is None:
        tolerance = DEFAULT_TOLERANCE_DAYS
    return Entity(
        id=existing_id or payload.get("id") or new_id("ent"),
        name=str(payload.get("name") or ""),
        entity_type=entity_type,
        region=str(payload.get("region") or ""),
        capacity=_optional_int(payload.get("capacity")),
        demand=_optional_int(payload.get("demand")),
        tolerance_days=_optional_int(tolerance),
        notes=str(payload.get("notes") or ""),
        x=_optional_float(payload.get("x")),
        y=_optional_float(payload.get("y")),
    )


def _relationship_from_payload(payload: dict[str, Any], existing_id: str | None) -> Relationship:
    try:
        return Relationship(
            id=existing_id or payload.get("id") or new_id("rel"),
            source_id=str(payload.get("source_id") or ""),
            target_id=str(payload.get("target_id") or ""),
            capacity=int(payload["capacity"]),
            lead_time_days=int(payload["lead_time_days"]),
            unit_cost=float(payload["unit_cost"]),
            reliability=float(payload["reliability"]),
            commodity=str(payload.get("commodity") or DEFAULT_COMMODITY),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise StoreError("Relationship payload is missing required numeric fields.") from exc


def _remap_network(
    network: Network, return_map: bool = False
) -> Network | tuple[Network, dict[str, str]]:
    id_map = {entity.id: new_id("ent") for entity in network.entities}
    entities = [
        Entity(
            id=id_map[entity.id],
            name=entity.name,
            entity_type=entity.entity_type,
            region=entity.region,
            capacity=entity.capacity,
            demand=entity.demand,
            tolerance_days=entity.tolerance_days,
            notes=entity.notes,
            x=entity.x,
            y=entity.y,
        )
        for entity in network.entities
    ]
    relationships = []
    for rel in network.relationships:
        new_rel_id = new_id("rel")
        id_map[rel.id] = new_rel_id
        relationships.append(
            Relationship(
                id=new_rel_id,
                source_id=id_map[rel.source_id],
                target_id=id_map[rel.target_id],
                capacity=rel.capacity,
                lead_time_days=rel.lead_time_days,
                unit_cost=rel.unit_cost,
                reliability=rel.reliability,
                commodity=rel.commodity,
            )
        )
    remapped = Network(entities=entities, relationships=relationships)
    if return_map:
        return remapped, id_map
    return remapped


def _optional_int(value: Any) -> int | None:
    if value is None or value == "":
        return None
    return int(value)


def _optional_float(value: Any) -> float | None:
    if value is None or value == "":
        return None
    return float(value)
