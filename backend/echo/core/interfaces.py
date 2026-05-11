"""Abstract interfaces for swappable infrastructure.

The MVP implements these against ChromaDB / NetworkX / filesystem JSON.
Production swaps to pgvector+Postgres / Neo4j / S3 by writing new adapters
in `echo/memory/*` — call sites never change.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from .schemas import (
    DiaryEntry,
    GraphEdge,
    GraphNode,
    MemoryChunk,
    PetProfile,
    RetrievedChunk,
)


# ---------- Vector store ----------


class VectorStore(ABC):
    @abstractmethod
    def upsert(self, chunks: Sequence[MemoryChunk], embeddings: Sequence[Sequence[float]]) -> None: ...

    @abstractmethod
    def query(
        self,
        embedding: Sequence[float],
        user_id: str,
        pet_id: str,
        top_k: int = 10,
        where: dict | None = None,
    ) -> list[RetrievedChunk]: ...

    @abstractmethod
    def delete_user(self, user_id: str) -> None: ...

    @abstractmethod
    def count(self, user_id: str, pet_id: str) -> int: ...


# ---------- Graph store ----------


class GraphStore(ABC):
    @abstractmethod
    def add_node(self, node: GraphNode) -> None: ...

    @abstractmethod
    def add_edge(self, edge: GraphEdge) -> None: ...

    @abstractmethod
    def neighbors(
        self, node_id: str, edge_types: list[str] | None = None, hops: int = 1
    ) -> list[GraphNode]: ...

    @abstractmethod
    def find_by_type_and_label(
        self, user_id: str, pet_id: str, node_type: str, label: str
    ) -> GraphNode | None: ...

    @abstractmethod
    def diaries_mentioning(self, user_id: str, pet_id: str, label: str) -> list[str]:
        """Multi-hop convenience: place/activity/emotion label → diary_ids."""

    @abstractmethod
    def grounding_whitelist(self, user_id: str, pet_id: str) -> dict[str, list[str]]:
        """Return {place: [...], activity: [...], person: [...], emotion: [...]} —
        the set of entities that the pet actually has in their graph. Used by
        Generation Agent to refuse hallucinated entities."""

    @abstractmethod
    def export_html(self, user_id: str, pet_id: str, output_path: str) -> str: ...

    @abstractmethod
    def to_dict(self, user_id: str, pet_id: str) -> dict: ...

    @abstractmethod
    def persist(self) -> None: ...


# ---------- Profile store ----------


class ProfileStore(ABC):
    @abstractmethod
    def get(self, user_id: str, pet_id: str) -> PetProfile | None: ...

    @abstractmethod
    def upsert(self, profile: PetProfile) -> None: ...


# ---------- Diary store (full diary text persistence, separate from embeddings) ----------


class DiaryStore(ABC):
    @abstractmethod
    def save(self, entry: DiaryEntry) -> None: ...

    @abstractmethod
    def get(self, user_id: str, pet_id: str, diary_id: str) -> DiaryEntry | None: ...

    @abstractmethod
    def list_all(self, user_id: str, pet_id: str) -> list[DiaryEntry]: ...


# ---------- LLM provider ----------


class LLMProvider(ABC):
    @abstractmethod
    def complete(
        self,
        system: str,
        user: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.7,
        json_mode: bool = False,
    ) -> str: ...

    @abstractmethod
    def vision(
        self,
        system: str,
        user: str,
        image_path: str,
        *,
        max_tokens: int = 1024,
        temperature: float = 0.3,
        json_mode: bool = False,
    ) -> str: ...


class EmbeddingProvider(ABC):
    @abstractmethod
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

    @property
    @abstractmethod
    def dim(self) -> int: ...
