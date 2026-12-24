"""FastAPI application for the supply-chain network simulator."""

from __future__ import annotations

from contextlib import asynccontextmanager

import sqlite3

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse

from .config import cors_origins
from .db import connect, init_db
from .packs import list_packs
from .schemas import (
    EntityPatch,
    EntityWrite,
    CompareRequest,
    DisruptionWrite,
    NetworkReplace,
    RelationshipPatch,
    RelationshipWrite,
    ScenarioClone,
    ScenarioCreate,
    ScenarioUpdate,
)
from .store import ScenarioStore, StoreError


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Supply Chain Network Simulator",
    description=(
        "Teaching model for editing a directed supply network, storing scenarios, "
        "and later simulating disruptions. Not a real-world optimizer."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def store_for(request: Request) -> ScenarioStore:
    connection = connect()
    request.state.db = connection
    return ScenarioStore(connection)


@app.middleware("http")
async def close_db(request: Request, call_next):
    try:
        response = await call_next(request)
        connection = getattr(request.state, "db", None)
        if connection is not None:
            connection.commit()
        return response
    except Exception:
        connection = getattr(request.state, "db", None)
        if connection is not None:
            connection.rollback()
        raise
    finally:
        connection = getattr(request.state, "db", None)
        if connection is not None:
            connection.close()


@app.exception_handler(StoreError)
async def store_error_handler(_request: Request, exc: StoreError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "issues": exc.issues},
    )


@app.exception_handler(sqlite3.IntegrityError)
async def integrity_error_handler(_request: Request, _exc: sqlite3.IntegrityError):
    return JSONResponse(
        status_code=409,
        content={
            "detail": "The write conflicted with stored network data and was rolled back.",
            "issues": [],
        },
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "model": "teaching"}


@app.get("/api/packs")
def packs():
    return {"packs": list_packs()}


@app.get("/api/scenarios")
def list_scenarios(request: Request):
    return {"scenarios": store_for(request).list_scenarios()}


@app.post("/api/scenarios", status_code=201)
def create_scenario(payload: ScenarioCreate, request: Request):
    return store_for(request).create_scenario(
        payload.name, payload.description, payload.pack_id
    )


@app.get("/api/scenarios/{scenario_id}")
def get_scenario(scenario_id: str, request: Request):
    return store_for(request).get_scenario(scenario_id)


@app.patch("/api/scenarios/{scenario_id}")
def update_scenario(scenario_id: str, payload: ScenarioUpdate, request: Request):
    return store_for(request).update_scenario(
        scenario_id, payload.name, payload.description
    )


@app.delete("/api/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: str, request: Request):
    store_for(request).delete_scenario(scenario_id)
    return None


@app.post("/api/scenarios/{scenario_id}/clone", status_code=201)
def clone_scenario(scenario_id: str, payload: ScenarioClone, request: Request):
    return store_for(request).clone_scenario(scenario_id, payload.name)


@app.put("/api/scenarios/{scenario_id}/network")
def replace_network(scenario_id: str, payload: NetworkReplace, request: Request):
    return store_for(request).replace_network(scenario_id, payload.model_dump())


@app.post("/api/scenarios/{scenario_id}/entities", status_code=201)
def add_entity(scenario_id: str, payload: EntityWrite, request: Request):
    return store_for(request).add_entity(scenario_id, payload.model_dump())


@app.patch("/api/scenarios/{scenario_id}/entities/{entity_id}")
def update_entity(scenario_id: str, entity_id: str, payload: EntityPatch, request: Request):
    data = {key: value for key, value in payload.model_dump().items() if value is not None}
    return store_for(request).update_entity(scenario_id, entity_id, data)


@app.delete("/api/scenarios/{scenario_id}/entities/{entity_id}")
def delete_entity(scenario_id: str, entity_id: str, request: Request):
    return store_for(request).delete_entity(scenario_id, entity_id)


@app.post("/api/scenarios/{scenario_id}/relationships", status_code=201)
def add_relationship(scenario_id: str, payload: RelationshipWrite, request: Request):
    return store_for(request).add_relationship(scenario_id, payload.model_dump())


@app.patch("/api/scenarios/{scenario_id}/relationships/{relationship_id}")
def update_relationship(
    scenario_id: str, relationship_id: str, payload: RelationshipPatch, request: Request
):
    data = {key: value for key, value in payload.model_dump().items() if value is not None}
    return store_for(request).update_relationship(scenario_id, relationship_id, data)


@app.delete("/api/scenarios/{scenario_id}/relationships/{relationship_id}")
def delete_relationship(scenario_id: str, relationship_id: str, request: Request):
    return store_for(request).delete_relationship(scenario_id, relationship_id)


@app.get("/api/scenarios/{scenario_id}/summary")
def scenario_summary(scenario_id: str, request: Request):
    scenario = store_for(request).get_scenario(scenario_id)
    return scenario["summary"]


@app.post("/api/scenarios/{scenario_id}/disruptions", status_code=201)
def add_disruption(scenario_id: str, payload: DisruptionWrite, request: Request):
    return store_for(request).add_disruption(scenario_id, payload.model_dump())


@app.delete("/api/scenarios/{scenario_id}/disruptions/{disruption_id}")
def delete_disruption(scenario_id: str, disruption_id: str, request: Request):
    return store_for(request).delete_disruption(scenario_id, disruption_id)


@app.delete("/api/scenarios/{scenario_id}/disruptions")
def clear_disruptions(scenario_id: str, request: Request):
    return store_for(request).clear_disruptions(scenario_id)


@app.post("/api/scenarios/{scenario_id}/simulate")
def simulate_scenario(scenario_id: str, request: Request):
    return store_for(request).simulate(scenario_id)


@app.get("/api/scenarios/{scenario_id}/analysis")
def analyze_scenario(scenario_id: str, request: Request):
    return store_for(request).analyze(scenario_id)


@app.post("/api/compare")
def compare(payload: CompareRequest, request: Request):
    return store_for(request).compare(payload.left_id, payload.right_id)


@app.get("/api/scenarios/{scenario_id}/report")
def scenario_report(scenario_id: str, request: Request):
    markdown = store_for(request).report(scenario_id)
    return PlainTextResponse(markdown, media_type="text/markdown; charset=utf-8")
