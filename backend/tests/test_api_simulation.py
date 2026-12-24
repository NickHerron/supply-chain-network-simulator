from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "sim.db"
    monkeypatch.setenv("SCNS_DB_PATH", str(db_file))
    monkeypatch.setattr(config, "db_path", lambda: db_file)
    init_db(db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_simulate_and_disrupt_sole_supplier(client: TestClient):
    scenario = client.post(
        "/api/scenarios",
        json={"name": "Single-source manufacturer", "pack_id": "single-source"},
    ).json()
    baseline = client.post(f"/api/scenarios/{scenario['id']}/simulate")
    assert baseline.status_code == 200
    assert baseline.json()["metrics"]["unmet_demand"] == 0

    supplier = next(
        entity for entity in scenario["network"]["entities"] if entity["entity_type"] == "supplier"
    )
    updated = client.post(
        f"/api/scenarios/{scenario['id']}/disruptions",
        json={
            "kind": "disruption",
            "target_kind": "entity",
            "target_id": supplier["id"],
            "note": "Mill outage",
        },
    )
    assert updated.status_code == 201
    assert len(updated.json()["disruptions"]) == 1

    disrupted = client.post(f"/api/scenarios/{scenario['id']}/simulate").json()
    assert disrupted["metrics"]["unmet_demand"] == scenario["summary"]["total_demand"]
    assert disrupted["metrics"]["service_level"] == 0

    cleared = client.delete(f"/api/scenarios/{scenario['id']}/disruptions")
    assert cleared.status_code == 200
    restored = client.post(f"/api/scenarios/{scenario['id']}/simulate").json()
    assert restored["metrics"]["service_level"] == 1


def test_invalid_delay_is_rejected(client: TestClient):
    scenario = client.post(
        "/api/scenarios",
        json={"name": "Dual-source plant", "pack_id": "dual-source"},
    ).json()
    supplier = next(
        entity for entity in scenario["network"]["entities"] if entity["entity_type"] == "supplier"
    )
    response = client.post(
        f"/api/scenarios/{scenario['id']}/disruptions",
        json={
            "kind": "delay",
            "target_kind": "entity",
            "target_id": supplier["id"],
            "extra_lead_time_days": 4,
        },
    )
    assert response.status_code == 422
