# Architecture

The simulator is a local teaching application. The browser edits a directed supply network. FastAPI stores scenarios in SQLite and runs the graph engine. NetworkX builds the directed graph used for validation, path search, and disconnect checks.

```text
Editor UI -> FastAPI -> SQLite scenario store
                    -> Graph engine
                         - entity and lane validation
                         - disruption, delay, and shortage application
                         - capacity-aware flow allocation
                         - alternate source paths
                         - disconnecting-node analysis
                         - scenario comparison and report export
```

## Boundaries

- `backend/app/domain` holds entities, relationships, and validation. It does not know about HTTP or SQLite.
- `backend/app/engine` applies events, allocates flow, finds alternate routes, and compares scenarios.
- `backend/app/store.py` persists scenarios and calls the engine.
- `frontend/src` renders the echelon map and sends edits to the API. Search and allocation stay on the server.

## Runtime

- API: `uvicorn app.main:app` on port 8000
- UI: Vite on port 5173, proxying `/api` to the backend
- Database: SQLite file from `SCNS_DB_PATH`, created on first start

There is no authentication. This is a single-user local demo.
