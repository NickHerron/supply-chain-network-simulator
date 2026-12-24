# Algorithm notes

This is a teaching model. The allocator is a documented heuristic, not a commercial supply optimizer.

## Graph rules

Firms are suppliers, manufacturers, distributors, and customers. A lane may only run downstream:

- supplier → manufacturer
- supplier → distributor
- manufacturer → distributor
- manufacturer → customer
- distributor → customer

The network must be a directed acyclic graph. Reverse lanes, same-echelon lanes, self-loops, and duplicate lanes are rejected.

Each lane carries:

- capacity, in units per planning period
- lead time, in days
- unit cost
- reliability, a probability in (0, 1]

Supply firms also have a throughput capacity. Customers have demand and a lead-time tolerance.

## Events

- **Delay** adds days to one lane. Path lead time is the sum of lane lead times. A path longer than the customer's tolerance cannot fill on-time demand.
- **Shortage** leaves a stated percent of a firm or lane capacity.
- **Disruption** takes a firm or lane offline. An offline firm carries no flow, and its lanes are removed from the working graph.

## Path capacity

A supplier-to-customer route is a simple directed path. Its capacity is the minimum of:

- the supplier's remaining capacity
- every lane capacity on the path
- every intermediate firm capacity on the path

Two lanes with different capacities are not treated as equal.

## Allocation

1. Enumerate simple paths from each supplier with remaining capacity to each customer.
2. Discard paths whose lead time exceeds the customer's tolerance.
3. Repeatedly choose the feasible path with the lowest unit cost, then the shorter lead time, then the higher reliability.
4. Push as many units as residual capacity and remaining demand allow.
5. Stop when no feasible path remains.

Unmet demand is demand that this process cannot fill. Service level is fulfilled demand divided by total demand. Weighted lead time is the demand-weighted average of filled units. Added lead time is the disrupted weighted lead time minus the undisrupted baseline on the same network.

## Single points of failure

A firm is a disconnecting node when removing it leaves at least one currently reachable customer with no directed path from any remaining supplier. Customers themselves are not counted as single points of failure.

## Alternate routes

After events are applied, the engine lists remaining supplier-to-customer paths with capacity, lead time, cost, reliability, and whether the path is inside the customer's tolerance.
