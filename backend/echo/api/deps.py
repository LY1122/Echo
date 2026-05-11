"""FastAPI dependencies.

For the 1-day MVP we resolve the tenant context from settings (single-user
demo). Production swaps this to extract from JWT/session middleware — call sites
unchanged.
"""
from __future__ import annotations

from fastapi import Header

from ..config import settings
from ..core.schemas import TenantContext


def tenant(
    x_user_id: str | None = Header(default=None),
    x_pet_id: str | None = Header(default=None),
) -> TenantContext:
    return TenantContext(
        user_id=x_user_id or settings.default_user_id,
        pet_id=x_pet_id or settings.default_pet_id,
    )
