from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.db import init_db
from app.engine.compare import compare_scenarios
from app.engine.disruptions import Disruption
from app.main import app
from app.packs import pack_network


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "compare.db"
    monkeypatch.setenv("SCNS_DB_PATH", str(db_file))
    monkeypatch.setattr(config, "db_path", lambda: db_file)
    init_db(db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_comparison_metrics_are_stable_for_a_seeded_pack():
    network = pack_network("dual-source")
    first = compare_scenarios(network, [], network, [])
    second = compare_scenarios(network, [], network, [])
    assert first["left"]["simulation"]["metrics"] == second["left"]["simulation"]["metrics"]
    assert first["deltas"]["unmet_demand"] == 0
    assert first["deltas"]["service_level"] == 0


def test_compare_endpoint_uses_two_stored_scenarios(client: TestClient):
    baseline = client.post(
        "/api/scenarios",
        json={"name": "Dual baseline", "pack_id": "dual-source"},
    ).json()
    disrupted = client.post(
        f"/api/scenarios/{baseline['id']}/clone",
        json={"name": "Dual primary outage"},
    ).json()
    supplier = next(
        entity
        for entity in disrupted["network"]["entities"]
        if entity["name"] == "Primary Forge"
    )
    client.post(
        f"/api/scenarios/{disrupted['id']}/disruptions",
        json={
            "kind": "disruption",
            "target_kind": "entity",
            "target_id": supplier["id"],
        },
    )
    response = client.post(
        "/api/compare",
        json={"left_id": baseline["id"], "right_id": disrupted["id"]},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["left"]["scenario"]["name"] == "Dual baseline"
    assert payload["right"]["scenario"]["name"] == "Dual primary outage"
    assert payload["left"]["simulation"]["metrics"]["service_level"] == 1
    assert payload["right"]["simulation"]["metrics"]["service_level"] == 1
    assert payload["deltas"]["added_lead_time_days"] is None or payload["right"]["simulation"]["metrics"]["added_lead_time_days"] > 0
    assert payload["right"]["simulation"]["metrics"]["weighted_lead_time_days"] > payload["left"]["simulation"]["metrics"]["weighted_lead_time_days"]

    again = client.post(
        "/api/compare",
        json={"left_id": baseline["id"], "right_id": disrupted["id"]},
    ).json()
    assert again["left"]["simulation"]["metrics"] == payload["left"]["simulation"]["metrics"]
    assert again["right"]["simulation"]["metrics"] == payload["right"]["simulation"]["metrics"]


def test_report_export_includes_definitions_and_disclaimer(client: TestClient):
    scenario = client.post(
        "/api/scenarios",
        json={"name": "Single-source manufacturer", "pack_id": "single-source"},
    ).json()
    report = client.get(f"/api/scenarios/{scenario['id']}/report")
    assert report.status_code == 200
    text = report.text
    assert "Teaching model" in text
    assert "Unmet demand" in text
    assert "Service level" in text
    assert "North Alloy" in text
    assert "not a purchasing recommendation" in text


def test_primary_outage_changes_weighted_lead_time_on_fixture():
    network = pack_network("dual-source")
    supplier = next(entity.id for entity in network.entities if entity.name == "Primary Forge")
    result = compare_scenarios(
        network,
        [],
        network,
        [Disruption(id="d1", kind="disruption", target_kind="entity", target_id=supplier)],
    )
    assert result["deltas"]["weighted_lead_time_days"] > 0
