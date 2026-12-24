# Schema

SQLite is the local scenario store. Foreign keys are enabled. Deleting a scenario deletes its firms, lanes, and events.

## scenarios

| Column | Meaning |
| --- | --- |
| id | Scenario identifier |
| name | Display name |
| description | Optional note |
| pack_id | Built-in pack used to create the scenario, if any |
| created_at | UTC timestamp |
| updated_at | UTC timestamp |

## entities

| Column | Meaning |
| --- | --- |
| id | Firm identifier |
| scenario_id | Owning scenario |
| name | Unique within the scenario, case-insensitive |
| entity_type | supplier, manufacturer, distributor, or customer |
| region | Optional region label |
| capacity | Units per period for supply firms |
| demand | Units per period for customers |
| tolerance_days | Customer on-time window |
| notes | Free text |
| x, y | Saved map position |

## relationships

| Column | Meaning |
| --- | --- |
| id | Lane identifier |
| scenario_id | Owning scenario |
| source_id | Upstream firm |
| target_id | Downstream firm |
| capacity | Units per period |
| lead_time_days | Days |
| unit_cost | Currency per unit |
| reliability | Probability in (0, 1] |
| commodity | Teaching label, default `units` |

## disruptions

| Column | Meaning |
| --- | --- |
| id | Event identifier |
| scenario_id | Owning scenario |
| kind | delay, shortage, or disruption |
| target_kind | entity or relationship |
| target_id | Firm or lane |
| extra_lead_time_days | Added days for a delay |
| remaining_capacity_pct | Remaining capacity for a shortage |
| note | Optional note |
| created_at | UTC timestamp |

Units are planning-period quantities. Times stored by the API are UTC.
