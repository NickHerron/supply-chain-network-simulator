"""Typed supply-network domain model and validation."""

from .graph import build_digraph, network_summary
from .models import (
    ALLOWED_RELATIONSHIPS,
    ENTITY_TYPES,
    Entity,
    EntityType,
    Network,
    Relationship,
)
from .validation import NetworkValidationError, ValidationIssue, validate_network

__all__ = [
    "ALLOWED_RELATIONSHIPS",
    "ENTITY_TYPES",
    "Entity",
    "EntityType",
    "Network",
    "NetworkValidationError",
    "Relationship",
    "ValidationIssue",
    "build_digraph",
    "network_summary",
    "validate_network",
]
