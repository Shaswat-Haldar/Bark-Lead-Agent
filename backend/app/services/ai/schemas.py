from __future__ import annotations

from pydantic import BaseModel, Field


class LeadScore(BaseModel):
    score: float = Field(..., ge=0.0, le=1.0)
    reason: str

