"""Pydantic request bodies for the HTTP API."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

EntityType = Literal["supplier", "manufacturer", "distributor", "customer"]


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = ""
    pack_id: str | None = None


class ScenarioUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    description: str | None = None


class ScenarioClone(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)


class EntityWrite(BaseModel):
    name: str
    entity_type: EntityType
    region: str = ""
    capacity: int | None = None
    demand: int | None = None
    tolerance_days: int | None = None
    notes: str = ""
    x: float | None = None
    y: float | None = None


class EntityPatch(BaseModel):
    name: str | None = None
    entity_type: EntityType | None = None
    region: str | None = None
    capacity: int | None = None
    demand: int | None = None
    tolerance_days: int | None = None
    notes: str | None = None
    x: float | None = None
    y: float | None = None


class RelationshipWrite(BaseModel):
    source_id: str
    target_id: str
    capacity: int
    lead_time_days: int
    unit_cost: float
    reliability: float
    commodity: str = "units"


class RelationshipPatch(BaseModel):
    source_id: str | None = None
    target_id: str | None = None
    capacity: int | None = None
    lead_time_days: int | None = None
    unit_cost: float | None = None
    reliability: float | None = None
    commodity: str | None = None


class NetworkReplace(BaseModel):
    entities: list[dict]
    relationships: list[dict]


class CompareRequest(BaseModel):
    left_id: str
    right_id: str


class DisruptionWrite(BaseModel):
    kind: Literal["delay", "shortage", "disruption"]
    target_kind: Literal["entity", "relationship"]
    target_id: str
    extra_lead_time_days: int = 0
    remaining_capacity_pct: float | None = None
    note: str = ""
