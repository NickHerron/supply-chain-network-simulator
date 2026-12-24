"""Built-in teaching networks. These are scenario packs, not live supply data."""

from __future__ import annotations

from typing import Any

from .domain.models import Entity, Network, Relationship

PACKS: dict[str, dict[str, Any]] = {
    "single-source": {
        "id": "single-source",
        "name": "Single-source manufacturer",
        "description": (
            "One supplier feeds one plant, one warehouse, and two customers. "
            "Removing the supplier disconnects every customer."
        ),
    },
    "dual-source": {
        "id": "dual-source",
        "name": "Dual-source plant",
        "description": (
            "A cheaper primary forge and a higher-capacity alternate forge both "
            "feed one plant. The alternate lane is slower and more expensive."
        ),
    },
    "regional-disruption": {
        "id": "regional-disruption",
        "name": "Regional disruption",
        "description": (
            "West and east regions each have a supplier and a warehouse. "
            "A west-region outage leaves east demand intact and west demand exposed."
        ),
    },
}


def list_packs() -> list[dict[str, Any]]:
    return [PACKS[key] for key in ("single-source", "dual-source", "regional-disruption")]


def pack_network(pack_id: str) -> Network:
    if pack_id == "single-source":
        return _single_source()
    if pack_id == "dual-source":
        return _dual_source()
    if pack_id == "regional-disruption":
        return _regional()
    raise KeyError(pack_id)


def _single_source() -> Network:
    return Network(
        entities=[
            Entity("s-north", "North Alloy", "supplier", "North", 120, x=80, y=160),
            Entity("m-harbor", "Harbor Assembly", "manufacturer", "Coast", 120, x=280, y=160),
            Entity("d-east", "East DC", "distributor", "East", 120, x=480, y=160),
            Entity("c-city", "City Retail", "customer", "East", demand=55, tolerance_days=18, x=700, y=90),
            Entity("c-inland", "Inland Retail", "customer", "East", demand=40, tolerance_days=18, x=700, y=230),
        ],
        relationships=[
            Relationship("e1", "s-north", "m-harbor", 120, 4, 3.2, 0.97),
            Relationship("e2", "m-harbor", "d-east", 120, 2, 1.8, 0.98),
            Relationship("e3", "d-east", "c-city", 70, 1, 1.1, 0.99),
            Relationship("e4", "d-east", "c-inland", 60, 2, 1.3, 0.96),
        ],
    )


def _dual_source() -> Network:
    return Network(
        entities=[
            Entity("s-primary", "Primary Forge", "supplier", "West", 45, x=80, y=90),
            Entity("s-alt", "Alternate Forge", "supplier", "East", 80, x=80, y=240),
            Entity("m-central", "Central Plant", "manufacturer", "Central", 100, x=320, y=165),
            Entity("d-hub", "Hub DC", "distributor", "Central", 100, x=520, y=165),
            Entity("c-oem", "OEM Buyer", "customer", "Central", demand=70, tolerance_days=16, x=720, y=165),
        ],
        relationships=[
            Relationship("e1", "s-primary", "m-central", 45, 3, 4.5, 0.98),
            Relationship("e2", "s-alt", "m-central", 80, 7, 6.8, 0.94),
            Relationship("e3", "m-central", "d-hub", 100, 2, 1.6, 0.99),
            Relationship("e4", "d-hub", "c-oem", 100, 1, 1.0, 0.99),
        ],
    )


def _regional() -> Network:
    return Network(
        entities=[
            Entity("s-west", "West Timber", "supplier", "West", 70, x=70, y=90),
            Entity("s-east", "East Timber", "supplier", "East", 70, x=70, y=260),
            Entity("m-west", "West Mill", "manufacturer", "West", 70, x=260, y=90),
            Entity("m-east", "East Mill", "manufacturer", "East", 70, x=260, y=260),
            Entity("d-west", "West DC", "distributor", "West", 70, x=460, y=90),
            Entity("d-east", "East DC", "distributor", "East", 70, x=460, y=260),
            Entity("c-west", "West Market", "customer", "West", demand=50, tolerance_days=14, x=680, y=90),
            Entity("c-east", "East Market", "customer", "East", demand=50, tolerance_days=14, x=680, y=260),
        ],
        relationships=[
            Relationship("e1", "s-west", "m-west", 70, 3, 3.4, 0.96),
            Relationship("e2", "s-east", "m-east", 70, 3, 3.4, 0.96),
            Relationship("e3", "m-west", "d-west", 70, 2, 1.7, 0.98),
            Relationship("e4", "m-east", "d-east", 70, 2, 1.7, 0.98),
            Relationship("e5", "d-west", "c-west", 70, 1, 1.2, 0.99),
            Relationship("e6", "d-east", "c-east", 70, 1, 1.2, 0.99),
            Relationship("e7", "d-east", "c-west", 30, 4, 2.4, 0.92),
        ],
    )
