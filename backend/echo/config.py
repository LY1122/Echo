"""Centralized config.

Reads from env (12-factor). All other modules import `settings` from here so
that swapping a provider or storage path requires no code change at call sites.

All default storage paths are anchored to the project root (the parent of
`backend/`) so the app behaves identically whether you run it from `backend/`,
the repo root, or anywhere else. Env vars still take precedence.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# echo/config.py  →  backend/echo/  →  backend/  →  <project_root>
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ---- App ----
    env: str = Field(default="dev", alias="ECHO_ENV")
    default_user_id: str = Field(default="rio_001", alias="ECHO_DEFAULT_USER_ID")
    default_pet_id: str = Field(default="doudou_001", alias="ECHO_DEFAULT_PET_ID")

    # ---- Providers (swap without code change) ----
    llm_provider: str = Field(default="anthropic", alias="ECHO_LLM_PROVIDER")
    llm_model: str = Field(default="claude-sonnet-4-5-20250929", alias="ECHO_LLM_MODEL")
    vision_provider: str = Field(default="anthropic", alias="ECHO_VISION_PROVIDER")
    vision_model: str = Field(default="claude-sonnet-4-5-20250929", alias="ECHO_VISION_MODEL")
    embedding_provider: str = Field(default="openai", alias="ECHO_EMBEDDING_PROVIDER")
    embedding_model: str = Field(default="text-embedding-3-small", alias="ECHO_EMBEDDING_MODEL")

    # ---- Storage paths (MVP filesystem; production swaps via core/ interfaces) ----
    # Defaults are anchored to PROJECT_ROOT so cwd does not matter.
    chroma_path: Path = Field(
        default=PROJECT_ROOT / "data" / "chroma_db", alias="ECHO_CHROMA_PATH"
    )
    graph_path: Path = Field(
        default=PROJECT_ROOT / "data" / "graph" / "context_graph.pkl",
        alias="ECHO_GRAPH_PATH",
    )
    profile_path: Path = Field(
        default=PROJECT_ROOT / "data" / "profiles", alias="ECHO_PROFILE_PATH"
    )
    seed_path: Path = Field(
        default=PROJECT_ROOT / "data" / "seed", alias="ECHO_SEED_PATH"
    )

    # ---- API ----
    api_host: str = Field(default="0.0.0.0", alias="ECHO_API_HOST")
    api_port: int = Field(default=8000, alias="ECHO_API_PORT")
    cors_origins: str = Field(default="http://localhost:3000", alias="ECHO_CORS_ORIGINS")

    # ---- Eval ----
    eval_output: Path = Field(
        default=PROJECT_ROOT / "backend" / "echo" / "evals" / "runs",
        alias="ECHO_EVAL_OUTPUT",
    )

    # ---- Provider keys (read directly so SDKs can pick them up too) ----
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")

    @field_validator("chroma_path", "graph_path", "profile_path", "seed_path", "eval_output")
    @classmethod
    def _anchor_relative_paths(cls, v: Path) -> Path:
        """Relative paths (from .env) are anchored to PROJECT_ROOT so the app
        behaves the same regardless of cwd."""
        v = Path(v)
        if not v.is_absolute():
            v = (PROJECT_ROOT / v).resolve()
        return v


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
