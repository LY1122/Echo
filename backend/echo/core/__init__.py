"""Core layer: schemas, interfaces, logging.

Everything else in echo/ depends on this layer; this layer depends on nothing
inside echo/. This is the boundary that lets us swap infrastructure cleanly.
"""
from .logging import get_logger, setup_logging
from .schemas import (
    DiaryEntry,
    EvalCase,
    EvalResult,
    GraphEdge,
    GraphNode,
    MemoryChunk,
    MemoryNarrative,
    PetProfile,
    RetrievedChunk,
    TenantContext,
)

__all__ = [
    "DiaryEntry",
    "EvalCase",
    "EvalResult",
    "GraphEdge",
    "GraphNode",
    "MemoryChunk",
    "MemoryNarrative",
    "PetProfile",
    "RetrievedChunk",
    "TenantContext",
    "get_logger",
    "setup_logging",
]
