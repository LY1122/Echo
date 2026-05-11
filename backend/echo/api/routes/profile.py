"""Profile (semantic memory / pet card) endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from ...core.schemas import PetProfile, TenantContext
from ...memory import get_profile_store
from ..deps import tenant

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=PetProfile)
def get_profile(t: TenantContext = Depends(tenant)) -> PetProfile:
    p = get_profile_store().get(t.user_id, t.pet_id)
    if not p:
        raise HTTPException(404, "profile not found")
    return p


@router.put("", response_model=PetProfile)
def upsert_profile(profile: PetProfile, t: TenantContext = Depends(tenant)) -> PetProfile:
    profile.user_id = t.user_id
    profile.pet_id = t.pet_id
    get_profile_store().upsert(profile)
    return profile
