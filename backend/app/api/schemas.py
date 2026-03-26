from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class LeadIn(BaseModel):
    title: str
    description: str = ""
    budget: str = ""
    location: str = ""


class LeadOut(BaseModel):
    id: int
    title: str
    description: str
    budget: str
    location: str
    score: float | None
    score_reason: str | None
    proposal_text: str | None
    created_at: datetime
    updated_at: datetime


class TriggerResponse(BaseModel):
    task_id: str = Field(..., description="Celery task id")


class TaskStatusOut(BaseModel):
    task_id: str
    state: str
    result: str | None = None
    error: str | None = None

