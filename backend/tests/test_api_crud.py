from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test.db"
    monkeypatch.setenv("SCNS_DB_PATH", str(db_file))
    monkeypatch.setattr(config, "db_path", lambda: db_file)
    init_db(db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_health_and_packs(client: TestClient):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["model"] == "teaching"
    packs = client.get("/api/packs").json()["packs"]
    assert {pack["id"] for pack in packs} == {
        "single-source",
        "dual-source",
        "regional-disruption",
    }


def test_create_pack_and_round_trip(client: TestClient):
    created = client.post(
        "/api/scenarios",
        json={"name": "Single-source manufacturer", "pack_id": "single-source"},
    )
    assert created.status_code == 201
    scenario = created.json()
    assert scenario["summary"]["entity_count"] == 5
    assert scenario["summary"]["relationship_count"] == 4
    fetched = client.get(f"/api/scenarios/{scenario['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["network"]["entities"][0]["name"]


def test_entity_and_relationship_crud(client: TestClient):
    scenario_id = client.post("/api/scenarios", json={"name": "Blank bench"}).json()["id"]

    supplier = client.post(
        f"/api/scenarios/{scenario_id}/entities",
        json={"name": "Forge A", "entity_type": "supplier", "capacity": 40, "region": "West"},
    )
    assert supplier.status_code == 201
    manufacturer = client.post(
        f"/api/scenarios/{scenario_id}/entities",
        json={"name": "Plant A", "entity_type": "manufacturer", "capacity": 40},
    )
    customer = client.post(
        f"/api/scenarios/{scenario_id}/entities",
        json={"name": "Buyer A", "entity_type": "customer", "demand": 25, "tolerance_days": 12},
    )
    assert manufacturer.status_code == 201
    assert customer.status_code == 201

    network = customer.json()["network"]
    ids = {entity["name"]: entity["id"] for entity in network["entities"]}

    linked = client.post(
        f"/api/scenarios/{scenario_id}/relationships",
        json={
            "source_id": ids["Forge A"],
            "target_id": ids["Plant A"],
            "capacity": 40,
            "lead_time_days": 3,
            "unit_cost": 4.2,
            "reliability": 0.97,
        },
    )
    assert linked.status_code == 201
    linked = client.post(
        f"/api/scenarios/{scenario_id}/relationships",
        json={
            "source_id": ids["Plant A"],
            "target_id": ids["Buyer A"],
            "capacity": 40,
            "lead_time_days": 2,
            "unit_cost": 1.5,
            "reliability": 0.99,
        },
    )
    assert linked.status_code == 201
    assert linked.json()["summary"]["disconnected_customers"] == []

    entity_id = ids["Plant A"]
    patched = client.patch(
        f"/api/scenarios/{scenario_id}/entities/{entity_id}",
        json={"capacity": 55, "notes": "Overtime shift"},
    )
    assert patched.status_code == 200
    plant = next(item for item in patched.json()["network"]["entities"] if item["id"] == entity_id)
    assert plant["capacity"] == 55

    rel_id = linked.json()["network"]["relationships"][0]["id"]
    rel_patch = client.patch(
        f"/api/scenarios/{scenario_id}/relationships/{rel_id}",
        json={"lead_time_days": 5},
    )
    assert rel_patch.status_code == 200

    deleted = client.delete(f"/api/scenarios/{scenario_id}/entities/{ids['Forge A']}")
    assert deleted.status_code == 200
    assert deleted.json()["summary"]["entity_count"] == 2
    assert deleted.json()["summary"]["relationship_count"] == 1


def test_invalid_edge_is_rejected_and_state_is_unchanged(client: TestClient):
    scenario = client.post(
        "/api/scenarios",
        json={"name": "Dual-source plant", "pack_id": "dual-source"},
    ).json()
    before = scenario["summary"]["relationship_count"]
    customer = next(
        entity for entity in scenario["network"]["entities"] if entity["entity_type"] == "customer"
    )
    supplier = next(
        entity for entity in scenario["network"]["entities"] if entity["entity_type"] == "supplier"
    )
    response = client.post(
        f"/api/scenarios/{scenario['id']}/relationships",
        json={
            "source_id": customer["id"],
            "target_id": supplier["id"],
            "capacity": 10,
            "lead_time_days": 1,
            "unit_cost": 1,
            "reliability": 0.9,
        },
    )
    assert response.status_code == 422
    assert response.json()["issues"]
    after = client.get(f"/api/scenarios/{scenario['id']}").json()
    assert after["summary"]["relationship_count"] == before


def test_loading_two_packs_does_not_collide(client: TestClient):
    first = client.post(
        "/api/scenarios",
        json={"name": "Single-source manufacturer", "pack_id": "single-source"},
    )
    second = client.post(
        "/api/scenarios",
        json={"name": "Dual-source plant", "pack_id": "dual-source"},
    )
    third = client.post(
        "/api/scenarios",
        json={"name": "Regional disruption", "pack_id": "regional-disruption"},
    )
    assert first.status_code == 201
    assert second.status_code == 201
    assert third.status_code == 201
    first_ids = {entity["id"] for entity in first.json()["network"]["entities"]}
    second_ids = {entity["id"] for entity in second.json()["network"]["entities"]}
    assert first_ids.isdisjoint(second_ids)
    assert second.json()["summary"]["entity_count"] == 5
    assert third.json()["summary"]["disconnected_customers"] == []


def test_missing_scenario_and_clone(client: TestClient):
    missing = client.get("/api/scenarios/does-not-exist")
    assert missing.status_code == 404

    created = client.post(
        "/api/scenarios",
        json={"name": "Regional disruption", "pack_id": "regional-disruption"},
    ).json()
    cloned = client.post(
        f"/api/scenarios/{created['id']}/clone",
        json={"name": "Regional copy"},
    )
    assert cloned.status_code == 201
    assert cloned.json()["name"] == "Regional copy"
    assert cloned.json()["summary"]["entity_count"] == created["summary"]["entity_count"]
    assert cloned.json()["id"] != created["id"]

    listed = client.get("/api/scenarios").json()["scenarios"]
    assert len(listed) == 2

    deleted = client.delete(f"/api/scenarios/{created['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/scenarios/{created['id']}").status_code == 404
