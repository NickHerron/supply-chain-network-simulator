from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config
from app.db import init_db
from app.main import app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "analysis.db"
    monkeypatch.setenv("SCNS_DB_PATH", str(db_file))
    monkeypatch.setattr(config, "db_path", lambda: db_file)
    init_db(db_file)
    with TestClient(app) as test_client:
        yield test_client


def test_analysis_endpoint_finds_spof_and_alternate_route(client: TestClient):
    single = client.post(
        "/api/scenarios",
        json={"name": "Single-source manufacturer", "pack_id": "single-source"},
    ).json()
    single_analysis = client.get(f"/api/scenarios/{single['id']}/analysis")
    assert single_analysis.status_code == 200
    spof_names = {item["name"] for item in single_analysis.json()["disconnecting_nodes"]}
    assert "North Alloy" in spof_names

    dual = client.post(
        "/api/scenarios",
        json={"name": "Dual-source plant", "pack_id": "dual-source"},
    ).json()
    dual_analysis = client.get(f"/api/scenarios/{dual['id']}/analysis").json()
    customer = dual_analysis["alternate_routes"][0]
    assert customer["route_count"] == 2
    assert {route["capacity"] for route in customer["routes"]} == {45, 80}
    supplier_names = {item["name"] for item in dual_analysis["disconnecting_nodes"]}
    assert "Primary Forge" not in supplier_names
    assert "Central Plant" in supplier_names
