# Supply Chain Network Simulator

A local teaching bench for editing a directed supply network, disrupting it, and comparing scenarios with graph algorithms and resilience metrics.

The model covers suppliers, manufacturers, distributors, and customers. A lane is a directed supply relationship with capacity, lead time, unit cost, and reliability. The application can take a firm or lane offline, add a transportation delay, or cut capacity, then recompute which demand can still be filled.

This is a classroom model of network structure and disruption. It is not a purchasing system, a live plant connection, or a real-world supply optimizer.

## Why it is useful

A drawing of boxes and arrows does not show whether a customer can still be served. This simulator keeps the picture tied to capacity, lead time, and connectivity:

- A sole supplier outage produces unmet demand.
- A dual-source plant can keep serving a customer if the alternate lane still has capacity.
- A delay that pushes a path past the customer's tolerance stops counting as on-time fill.
- A firm is reported as a single point of failure only when removing it disconnects a customer from every supplier.
- Two stored scenarios can be compared side by side.

## Stack

- Python, FastAPI, NetworkX, SQLite
- TypeScript, React, Vite, Cytoscape.js

No paid services are required.

## Install

Python 3.12 and Node.js 22 are enough for the documented path.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd frontend
npm install
cd ..
```

Copy `.env.example` to `.env` if you want to change the SQLite path or CORS origins. The defaults work for local use. Do not commit a real `.env` file.

## Run

Terminal 1, from the repository root with the virtualenv active:

```bash
uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Terminal 2:

```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`.

`scripts/dev.sh` starts both processes if the virtualenv and frontend dependencies are already the ones you want to use.

## Use

1. Load a teaching pack: single-source manufacturer, dual-source plant, or regional disruption.
2. Add firms and draw downstream lanes. Illegal directions and cycles are rejected.
3. Select a firm or lane, apply a delay, shortage, or disruption, and run the simulation.
4. Analyze the network to list disconnecting firms and capacity-limited alternate routes.
5. Clone a scenario, disrupt the copy, and compare the two stored scenarios.
6. Export a Markdown scenario report from the bench.

Built-in packs are fictional teaching networks.

## Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/ALGORITHMS.md](docs/ALGORITHMS.md), and [docs/SCHEMA.md](docs/SCHEMA.md).

The graph engine is a pure Python module with fixture networks. The UI does not allocate flow or search paths.

## Tests

```bash
source .venv/bin/activate
cd backend
pytest -q
```

The suite covers validation, CRUD, pack loading, sole-supplier unmet demand, dual-source alternate routes, delay and shortage effects, disconnecting nodes, stable scenario comparison, and report export.

Frontend production build:

```bash
cd frontend
npm run build
```

## Screenshots

These images are from the running local application.

![Single-source network on the echelon bench](docs/screenshots/network-bench.png)

![Sole-supplier disruption with unmet demand](docs/screenshots/disruption-unmet-demand.png)

![Dual-source resilience analysis with two capacity-limited routes](docs/screenshots/resilience-routes.png)

![Side-by-side scenario comparison](docs/screenshots/scenario-comparison.png)

## Limitations

- The allocator is a greedy cheapest-feasible-path heuristic. It respects capacity, but it is not a proven global optimum.
- One planning period is modeled. Inventory, multi-period recovery, and stochastic lead times are out of scope.
- Reliability is stored and shown on routes. Service level is based on allocated units, not a Monte Carlo reliability simulation.
- The demo is single-user and unauthenticated.
- Networks are meant to stay small enough to read, on the order of tens of firms.
- Results are teaching outputs. They are not sourcing advice.

## License

MIT. See [LICENSE](LICENSE).
