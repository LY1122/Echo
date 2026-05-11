"""Domain schemas — single source of truth, shared across agents/api/storage.

Every persisted entity carries `user_id` from day 1 so that production multi-tenant
deployment (Postgres row-level security / Chroma per-tenant collections) requires
zero schema migration.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

# ---------- Identity ----------


class TenantContext(BaseModel):
    """Carried with every request. Production layer wires this from auth middleware."""

    user_id: str
    pet_id: str


# ---------- Profile (user-level model of the pet, distinct from semantic facts) ----------


class PetProfile(BaseModel):
    user_id: str
    pet_id: str
    name: str
    species: str
    breed: str | None = None
    birthday: str | None = None
    passed_away: str | None = None

    personality: list[str] = Field(default_factory=list)
    habits: list[str] = Field(default_factory=list)
    physical_marks: list[str] = Field(default_factory=list)
    favorite_places: list[str] = Field(default_factory=list)
    favorite_activities: list[str] = Field(default_factory=list)
    favorite_foods: list[str] = Field(default_factory=list)
    key_people: list[str] = Field(default_factory=list)


# ---------- Episodic memory (a diary entry) ----------


class DiaryEntry(BaseModel):
    """Atomic unit of episodic memory. Per-diary storage by default; long entries are
    secondary-split inside the Memory Agent before embedding."""

    diary_id: str
    user_id: str
    pet_id: str
    date: str  # ISO yyyy-mm-dd
    text: str
    photo_path: str | None = None

    # auto-extracted at ingest time
    image_description: str | None = None
    location: str | None = None
    activities: list[str] = Field(default_factory=list)
    emotions: list[str] = Field(default_factory=list)
    people: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=datetime.utcnow)


# ---------- Vector store payload ----------


class MemoryChunk(BaseModel):
    """What actually lands in the vector store. May be 1:1 with DiaryEntry or
    multiple chunks per long diary."""

    chunk_id: str
    diary_id: str
    user_id: str
    pet_id: str
    text: str  # the embed-able body (diary text + image description)
    metadata: dict = Field(default_factory=dict)


class RetrievedChunk(BaseModel):
    chunk_id: str
    diary_id: str
    text: str
    score: float  # combined: vector similarity → reranker → final
    metadata: dict = Field(default_factory=dict)


# ---------- Graph (Context Graph nodes/edges) ----------

NodeType = Literal["Pet", "Date", "Place", "Activity", "Emotion", "Person", "Photo", "DiaryEntry"]
EdgeType = Literal[
    "HAS_TRAIT",
    "OCCURRED_ON",
    "MENTIONS_PLACE",
    "MENTIONS_ACTIVITY",
    "MENTIONS_EMOTION",
    "MENTIONS_PERSON",
    "HAS_PHOTO",
    "DEPICTS",
]


class GraphNode(BaseModel):
    node_id: str
    node_type: NodeType
    label: str
    user_id: str
    pet_id: str
    properties: dict = Field(default_factory=dict)


class GraphEdge(BaseModel):
    src: str
    dst: str
    edge_type: EdgeType
    user_id: str
    pet_id: str
    properties: dict = Field(default_factory=dict)


# ---------- Generation output ----------


class MemoryNarrative(BaseModel):
    """Output of the Generation Agent — the daily memory card."""

    user_id: str
    pet_id: str
    generated_at: datetime = Field(default_factory=datetime.utcnow)

    narrative: str
    referenced_diary_ids: list[str] = Field(default_factory=list)
    grounding_entities: list[str] = Field(default_factory=list)
    avatar_image: str | None = None  # relative path under data/assets/

    context: dict = Field(default_factory=dict)  # date, weather, days_since_loss...


# ---------- Evaluation ----------


class EvalCase(BaseModel):
    query: str
    expected_diary_ids: list[str]  # ground truth top-k
    notes: str | None = None


class EvalResult(BaseModel):
    query: str
    retrieved_diary_ids: list[str]
    precision_at_3: float
    grounding_score: float  # 0..3 LLM-as-judge
    grounding_explanation: str
    narrative: str | None = None
